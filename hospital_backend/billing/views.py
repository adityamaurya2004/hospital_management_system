"""Views for billing, payments, backend-verified online payments, refunds, PDFs, and expenses."""

import secrets
from decimal import Decimal
from django.conf import settings
from django.db import transaction
from django.db.models import Q, Sum
from django.utils import timezone
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import HospitalSettings
from accounts.permissions import IsHospitalAdminOrSuperAdmin, IsPatientRecordOwner, IsReceptionistOrAdmin, IsSuperAdmin
from accounts.utils import log_audit_event
from config.pdf import serve_private_pdf
from notifications.models import EmailNotification
from notifications.services import enqueue_email
from .models import HospitalExpense, Invoice, InvoiceItem, Payment, Refund
from .serializers import (
    ApplyDiscountSerializer,
    HospitalExpenseSerializer,
    InitiateOnlinePaymentSerializer,
    InvoiceItemSerializer,
    InvoiceSerializer,
    PaymentSerializer,
    ProcessRefundSerializer,
    RecordOfflinePaymentSerializer,
    RefundSerializer,
    VerifyOnlinePaymentSerializer,
)
from .services import (
    compute_gateway_signature,
    finalize_verified_payment,
    generate_invoice_pdf,
    generate_payment_receipt_pdf,
    verify_gateway_signature,
)


class InvoiceViewSet(viewsets.ModelViewSet):
    """
    - Receptionist / Hospital Admin / Super Admin: view, create invoices, add charges, send reminders.
    - Hospital Admin / Super Admin: authorize discounts.
    - Patient: read-only access ONLY to own invoices + download own invoice PDF.
    """

    serializer_class = InvoiceSerializer
    http_method_names = ['get', 'post', 'head', 'options']

    def get_permissions(self):
        if self.action in {'create', 'add_item', 'send_reminder'}:
            return [IsReceptionistOrAdmin()]
        if self.action == 'apply_discount':
            return [IsHospitalAdminOrSuperAdmin()]
        return [permissions.IsAuthenticated(), IsPatientRecordOwner()]

    def get_queryset(self):
        user = self.request.user
        qs = Invoice.objects.select_related('patient', 'admission', 'appointment').prefetch_related('items', 'payments__receipt', 'refunds')
        if user.is_patient:
            qs = qs.filter(patient__user=user)
        elif not (user.is_super_admin or user.is_hospital_admin or user.is_receptionist):
            return Invoice.objects.none()

        inv_status = self.request.query_params.get('status')
        patient_id = self.request.query_params.get('patient')
        uhid = (self.request.query_params.get('uhid') or '').strip()
        search = (self.request.query_params.get('search') or '').strip()

        if inv_status:
            qs = qs.filter(status=inv_status)
        if patient_id:
            qs = qs.filter(patient_id=patient_id)
        if uhid:
            qs = qs.filter(Q(patient__uhid__iexact=uhid) | Q(patient_uhid_snapshot__iexact=uhid))
        if search:
            qs = qs.filter(
                Q(invoice_number__icontains=search)
                | Q(patient__uhid__icontains=search)
                | Q(patient__full_name__icontains=search)
                | Q(patient_uhid_snapshot__icontains=search)
                | Q(patient_name_snapshot__icontains=search)
            )
        return qs

    @action(detail=True, methods=['post'], url_path='add-item')
    def add_item(self, request, pk=None):
        invoice = self.get_object()
        if invoice.status in {Invoice.Status.CANCELLED, Invoice.Status.REFUNDED}:
            return Response({'detail': 'Cannot add items to a cancelled or refunded invoice.'}, status=status.HTTP_409_CONFLICT)
        serializer = InvoiceItemSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            InvoiceItem.objects.create(invoice=invoice, **serializer.validated_data)
            invoice.recalculate_totals()
            invoice.pdf_path = generate_invoice_pdf(invoice)
            invoice.save(update_fields=['pdf_path'])
        return Response(InvoiceSerializer(invoice).data)

    @action(detail=True, methods=['post'], url_path='apply-discount')
    def apply_discount(self, request, pk=None):
        """Only Hospital Admin or Super Admin can authorize invoice discounts."""
        invoice = self.get_object()
        serializer = ApplyDiscountSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        amount = serializer.validated_data['discount_amount']
        if amount > invoice.subtotal:
            return Response({'detail': 'Discount cannot exceed invoice subtotal.'}, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            invoice.discount_amount = amount
            invoice.discount_reason = serializer.validated_data['discount_reason']
            invoice.discount_authorized_by = request.user
            invoice.recalculate_totals()
            invoice.pdf_path = generate_invoice_pdf(invoice)
            invoice.save(update_fields=['pdf_path'])

        log_audit_event(
            request=request,
            action='INVOICE_DISCOUNT_AUTHORIZED',
            resource_type='Invoice',
            resource_id=str(invoice.id),
            patient_uhid=invoice.patient_uhid_display,
            details={'discount_amount': str(amount), 'reason': invoice.discount_reason},
        )
        return Response(InvoiceSerializer(invoice).data)

    @action(detail=True, methods=['post'], url_path='send-reminder')
    def send_reminder(self, request, pk=None):
        invoice = self.get_object()
        if invoice.patient is None:
            return Response({'detail': 'Cannot send payment reminder because the patient account was deleted.'}, status=status.HTTP_400_BAD_REQUEST)
        if invoice.balance_due <= Decimal('0.00'):
            return Response({'detail': 'Invoice has no pending balance.'}, status=status.HTTP_400_BAD_REQUEST)
        hospital = HospitalSettings.get_solo()
        if not invoice.pdf_path:
            invoice.pdf_path = generate_invoice_pdf(invoice)
            invoice.save(update_fields=['pdf_path'])
        notif = enqueue_email(
            recipient_email=invoice.patient.email,
            recipient_name=invoice.patient.full_name,
            patient=invoice.patient,
            reference_number=invoice.invoice_number,
            event_type=EmailNotification.EventType.PAYMENT_REMINDER,
            subject=f'Pending Payment Reminder - {invoice.invoice_number}',
            heading='Hospital Payment Reminder',
            intro='This is a gentle reminder regarding an open balance on your hospital invoice.',
            details=[
                ('Invoice Number', invoice.invoice_number),
                ('Total Billed', f'{hospital.currency_symbol} {invoice.total_amount:.2f}'),
                ('Amount Paid', f'{hospital.currency_symbol} {invoice.paid_amount:.2f}'),
                ('Pending Balance', f'{hospital.currency_symbol} {invoice.balance_due:.2f}'),
            ],
            attachment_path=invoice.pdf_path,
            attachment_filename=f'{invoice.invoice_number}.pdf',
            sync=True,
        )
        if notif.status != EmailNotification.Status.SENT:
            return Response(
                {'detail': f'Failed to deliver payment reminder email: {notif.last_error or "SMTP error"}'},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        return Response({'detail': 'Pending payment reminder sent to patient email.'})

    @action(detail=True, methods=['post'], url_path='send-bill-email')
    def send_bill_email(self, request, pk=None):
        """Send itemized patient bill / invoice PDF synchronously from server to patient email."""
        invoice = self.get_object()
        if invoice.patient is None:
            return Response({'detail': 'Cannot email bill because the patient account was deleted.'}, status=status.HTTP_400_BAD_REQUEST)
        hospital = HospitalSettings.get_solo()
        invoice.pdf_path = generate_invoice_pdf(invoice)
        invoice.save(update_fields=['pdf_path'])
        notif = enqueue_email(
            recipient_email=invoice.patient.email,
            recipient_name=invoice.patient.full_name,
            patient=invoice.patient,
            reference_number=invoice.invoice_number,
            event_type=(
                EmailNotification.EventType.PAYMENT_REMINDER
                if invoice.balance_due > Decimal('0.00')
                else EmailNotification.EventType.PAYMENT_RECEIPT
            ),
            subject=f'Hospital Bill / Invoice - {invoice.invoice_number}',
            heading='Patient Hospital Bill & Itemized Invoice',
            intro='Please find attached your official itemized hospital bill / invoice PDF from the server.',
            details=[
                ('Invoice Number', invoice.invoice_number),
                ('Bill Type', invoice.get_bill_type_display()),
                ('Subtotal', f'{hospital.currency_symbol} {invoice.subtotal:.2f}'),
                ('Discount', f'{hospital.currency_symbol} {invoice.discount_amount:.2f}'),
                ('Tax', f'{hospital.currency_symbol} {invoice.tax_amount:.2f}'),
                ('Total Payable', f'{hospital.currency_symbol} {invoice.total_amount:.2f}'),
                ('Amount Paid', f'{hospital.currency_symbol} {invoice.paid_amount:.2f}'),
                ('Balance Due', f'{hospital.currency_symbol} {invoice.balance_due:.2f}'),
                ('Status', invoice.get_status_display()),
            ],
            attachment_path=invoice.pdf_path,
            attachment_filename=f'{invoice.invoice_number}.pdf',
            sync=True,
        )
        log_audit_event(
            request=request,
            action='INVOICE_BILL_EMAILED_FROM_SERVER',
            resource_type='Invoice',
            resource_id=str(invoice.id),
            patient_uhid=invoice.patient.uhid,
            details={'email_sent': notif.status == EmailNotification.Status.SENT},
        )
        if notif.status != EmailNotification.Status.SENT:
            return Response(
                {'detail': f'Server failed to email bill: {notif.last_error or "SMTP error"}'},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        return Response({'detail': f'Patient bill {invoice.invoice_number} sent from server to {invoice.patient.email}.'})

    @action(detail=True, methods=['get'])
    def pdf(self, request, pk=None):
        invoice = self.get_object()
        if not invoice.pdf_path:
            invoice.pdf_path = generate_invoice_pdf(invoice)
            invoice.save(update_fields=['pdf_path'])
        return serve_private_pdf(invoice.pdf_path, f'{invoice.invoice_number}.pdf')


class PaymentViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Payments and Receipts:
    - Offline payments (Cash/UPI/Card): Receptionist / Admin via /record-offline/
    - Online payments: /initiate-online/ -> backend gateway verification /verify-online/
      (Never trusts frontend confirmation alone!)
    - Refunds: Hospital Admin / Super Admin via /<id>/refund/
    - Patients: view own payments & download own PDF receipts only.
    """

    serializer_class = PaymentSerializer

    def get_permissions(self):
        if self.action == 'record_offline':
            return [IsReceptionistOrAdmin()]
        if self.action == 'refund':
            return [IsHospitalAdminOrSuperAdmin()]
        if self.action in {'initiate_online', 'verify_online', 'demo_gateway_authorize'}:
            return [permissions.IsAuthenticated()]
        return [permissions.IsAuthenticated(), IsPatientRecordOwner()]

    def get_queryset(self):
        user = self.request.user
        qs = Payment.objects.select_related('invoice', 'patient', 'collected_by', 'receipt').prefetch_related('refunds')
        if user.is_patient:
            qs = qs.filter(patient__user=user)
        elif not (user.is_super_admin or user.is_hospital_admin or user.is_receptionist):
            return Payment.objects.none()
        return qs

    @action(detail=False, methods=['post'], url_path='record-offline')
    def record_offline(self, request):
        serializer = RecordOfflinePaymentSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        payment = serializer.save()
        log_audit_event(
            request=request,
            action='PAYMENT_RECORDED_OFFLINE',
            resource_type='Payment',
            resource_id=str(payment.id),
            patient_uhid=payment.patient_uhid_display,
            details={'amount': str(payment.amount), 'method': payment.payment_method},
        )
        return Response(PaymentSerializer(payment).data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=['post'], url_path='initiate-online')
    def initiate_online(self, request):
        user = request.user
        if not (user.is_patient or user.is_receptionist or user.is_hospital_admin or user.is_super_admin):
            raise PermissionDenied('Not authorized to initiate online payments.')
        serializer = InitiateOnlinePaymentSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        payment = serializer.save()
        return Response(
            {
                'payment_id': str(payment.id),
                'transaction_id': payment.transaction_id,
                'gateway_order_id': payment.gateway_order_id,
                'amount': str(payment.amount),
                'status': payment.status,
            },
            status=status.HTTP_201_CREATED,
        )

    @action(detail=False, methods=['post'], url_path='verify-online')
    def verify_online(self, request):
        """
        Server-side payment gateway verification endpoint.
        Verifies HMAC-SHA256 gateway signature before marking any online payment successful.
        """
        serializer = VerifyOnlinePaymentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order_id = serializer.validated_data['gateway_order_id']
        gw_payment_id = serializer.validated_data['gateway_payment_id']
        signature = serializer.validated_data['gateway_signature']

        with transaction.atomic():
            payment = Payment.objects.select_for_update().select_related('invoice', 'patient').filter(
                gateway_order_id=order_id,
                payment_method=Payment.PaymentMethod.ONLINE,
            ).first()
            if not payment:
                return Response({'detail': 'Online payment order not found.'}, status=status.HTTP_404_NOT_FOUND)
            if request.user.is_patient and (not payment.patient or payment.patient.user_id != request.user.id):
                raise PermissionDenied('Cannot verify another patient\'s payment.')
            if payment.status == Payment.Status.VERIFIED:
                return Response(PaymentSerializer(payment).data)

            if not verify_gateway_signature(order_id, gw_payment_id, payment.amount, signature):
                payment.status = Payment.Status.FAILED
                payment.gateway_payment_id = gw_payment_id
                payment.save(update_fields=['status', 'gateway_payment_id', 'updated_at'])
                log_audit_event(
                    request=request,
                    action='ONLINE_PAYMENT_VERIFICATION_FAILED',
                    resource_type='Payment',
                    resource_id=str(payment.id),
                    patient_uhid=payment.patient_uhid_display,
                    details={'gateway_order_id': order_id},
                )
                return Response(
                    {'detail': 'Payment gateway signature verification failed. Payment NOT marked successful.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            payment.gateway_payment_id = gw_payment_id
            payment.gateway_signature = signature
            finalize_verified_payment(payment)

        log_audit_event(
            request=request,
            action='ONLINE_PAYMENT_VERIFIED',
            resource_type='Payment',
            resource_id=str(payment.id),
            patient_uhid=payment.patient_uhid_display,
            details={'gateway_order_id': order_id, 'amount': str(payment.amount)},
        )
        payment.refresh_from_db()
        return Response(PaymentSerializer(payment).data)

    @action(detail=False, methods=['post'], url_path='demo-gateway-authorize')
    def demo_gateway_authorize(self, request):
        """
        Development-mode simulated gateway callback generator (disabled when DEBUG=False).
        Computes a valid gateway_payment_id & HMAC signature as an external gateway would.
        """
        if not settings.DEBUG:
            return Response({'detail': 'Simulated gateway checkout is disabled in production.'}, status=status.HTTP_403_FORBIDDEN)
        order_id = request.data.get('gateway_order_id', '')
        payment = Payment.objects.filter(gateway_order_id=order_id, status=Payment.Status.INITIATED).first()
        if not payment:
            return Response({'detail': 'Pending gateway order not found.'}, status=status.HTTP_404_NOT_FOUND)
        if request.user.is_patient and (not payment.patient or payment.patient.user_id != request.user.id):
            raise PermissionDenied('Not authorized for this order.')
        gw_payment_id = f'GWPAY-{secrets.token_hex(5).upper()}'
        sig = compute_gateway_signature(order_id, gw_payment_id, payment.amount)
        return Response({
            'gateway_order_id': order_id,
            'gateway_payment_id': gw_payment_id,
            'gateway_signature': sig,
        })

    @action(detail=True, methods=['post'])
    def refund(self, request, pk=None):
        """Authorized Hospital Admin / Super Admin refund processing."""
        payment = self.get_object()
        if payment.status not in {Payment.Status.VERIFIED, Payment.Status.REFUNDED}:
            return Response({'detail': 'Only verified payments can be refunded.'}, status=status.HTTP_409_CONFLICT)

        serializer = ProcessRefundSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        refund_amount = serializer.validated_data['amount']

        with transaction.atomic():
            already_refunded = payment.refunds.aggregate(total=Sum('amount'))['total'] or Decimal('0.00')
            refundable = payment.amount - already_refunded
            if refund_amount > refundable:
                return Response(
                    {'detail': f'Refund amount exceeds remaining refundable amount ({refundable:.2f}).'},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            refund_obj = Refund.objects.create(
                payment=payment,
                invoice=payment.invoice,
                amount=refund_amount,
                reason=serializer.validated_data['reason'],
                authorized_by=request.user,
            )
            if refund_amount == refundable:
                payment.status = Payment.Status.REFUNDED
                payment.save(update_fields=['status', 'updated_at'])

            payment.invoice.recalculate_totals()
            payment.invoice.pdf_path = generate_invoice_pdf(payment.invoice)
            payment.invoice.save(update_fields=['pdf_path'])

        hospital = HospitalSettings.get_solo()
        if payment.patient is not None:
            enqueue_email(
                recipient_email=payment.patient.email,
                recipient_name=payment.patient.full_name,
                patient=payment.patient,
                reference_number=refund_obj.refund_number,
                event_type=EmailNotification.EventType.REFUND_CONFIRMATION,
                subject=f'Refund Processed - {refund_obj.refund_number}',
                heading='Refund Confirmation',
                intro='Your refund has been authorized and processed by hospital billing.',
                details=[
                    ('Refund Number', refund_obj.refund_number),
                    ('Original Transaction', payment.transaction_id),
                    ('Refund Amount', f'{hospital.currency_symbol} {refund_obj.amount:.2f}'),
                    ('Reason', refund_obj.reason),
                ],
            )
        log_audit_event(
            request=request,
            action='PAYMENT_REFUNDED',
            resource_type='Refund',
            resource_id=str(refund_obj.id),
            patient_uhid=payment.patient_uhid_display,
            details={'amount': str(refund_amount)},
        )
        return Response(RefundSerializer(refund_obj).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['get'], url_path='receipt-pdf')
    def receipt_pdf(self, request, pk=None):
        payment = self.get_object()
        receipt = getattr(payment, 'receipt', None)
        if not receipt or payment.status not in {Payment.Status.VERIFIED, Payment.Status.REFUNDED}:
            return Response({'detail': 'Receipt is only available for verified payments.'}, status=status.HTTP_404_NOT_FOUND)
        return serve_private_pdf(receipt.pdf_path, f'{receipt.receipt_number}.pdf')

    @action(detail=True, methods=['post'], url_path='send-receipt-email')
    def send_receipt_email(self, request, pk=None):
        payment = self.get_object()
        if payment.patient is None:
            return Response({'detail': 'Cannot email receipt because the patient account was deleted.'}, status=status.HTTP_400_BAD_REQUEST)
        receipt = getattr(payment, 'receipt', None)
        if not receipt or payment.status not in {Payment.Status.VERIFIED, Payment.Status.REFUNDED}:
            return Response({'detail': 'Receipt is only available for verified payments.'}, status=status.HTTP_404_NOT_FOUND)
        if not receipt.pdf_path:
            receipt.pdf_path = generate_payment_receipt_pdf(receipt)
            receipt.save(update_fields=['pdf_path'])
        hospital = HospitalSettings.get_solo()
        notif = enqueue_email(
            recipient_email=payment.patient.email,
            recipient_name=payment.patient.full_name,
            patient=payment.patient,
            reference_number=receipt.receipt_number,
            event_type=EmailNotification.EventType.PAYMENT_RECEIPT,
            subject=f'Official Payment Receipt - {receipt.receipt_number}',
            heading='Payment Receipt Copy',
            intro='Please find attached your official hospital payment receipt PDF from the server.',
            details=[
                ('Receipt Number', receipt.receipt_number),
                ('Transaction ID', payment.transaction_id),
                ('Invoice Number', payment.invoice.invoice_number),
                ('Amount Paid', f'{hospital.currency_symbol} {payment.amount:.2f}'),
                ('Payment Method', payment.get_payment_method_display()),
            ],
            attachment_path=receipt.pdf_path,
            attachment_filename=f'{receipt.receipt_number}.pdf',
            sync=True,
        )
        log_audit_event(
            request=request,
            action='PAYMENT_RECEIPT_EMAILED_FROM_SERVER',
            resource_type='PaymentReceipt',
            resource_id=str(receipt.id),
            patient_uhid=payment.patient.uhid,
            details={'email_sent': notif.status == EmailNotification.Status.SENT},
        )
        if notif.status != EmailNotification.Status.SENT:
            return Response(
                {'detail': f'Server failed to email receipt: {notif.last_error or "SMTP error"}'},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        return Response({'detail': f'Payment receipt {receipt.receipt_number} sent from server to {payment.patient.email}.'})


class HospitalExpenseViewSet(viewsets.ModelViewSet):
    """Super-Admin-only hospital expense tracking for Income vs Expense analytics."""

    serializer_class = HospitalExpenseSerializer
    permission_classes = [IsSuperAdmin]

    def get_queryset(self):
        qs = HospitalExpense.objects.select_related('recorded_by').all()
        category = self.request.query_params.get('category')
        if category:
            qs = qs.filter(category=category)
        return qs

    def perform_create(self, serializer):
        exp = serializer.save(recorded_by=self.request.user)
        log_audit_event(
            request=self.request,
            action='EXPENSE_RECORDED',
            resource_type='HospitalExpense',
            resource_id=str(exp.id),
            details={'amount': str(exp.amount), 'category': exp.category},
        )

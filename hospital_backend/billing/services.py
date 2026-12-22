"""Billing business logic, PDF generation, HMAC gateway verification, and invoice sync."""

import hashlib
import hmac
import math
from decimal import Decimal
from django.conf import settings
from django.db import transaction
from django.utils import timezone

from accounts.models import HospitalSettings
from config.pdf import render_hospital_pdf
from notifications.models import EmailNotification
from notifications.services import enqueue_email
from .models import Invoice, InvoiceItem, Payment, PaymentReceipt


def generate_invoice_pdf(invoice: Invoice) -> str:
    hospital = HospitalSettings.get_solo()
    sym = hospital.currency_symbol
    item_rows = [
        [
            item.get_charge_type_display(),
            item.description,
            f'{item.quantity:.2f}',
            f'{sym} {item.unit_price:.2f}',
            f'{sym} {item.total_price:.2f}',
        ]
        for item in invoice.items.all()
    ]
    return render_hospital_pdf(
        subfolder='invoices',
        filename=f'{invoice.invoice_number}.pdf',
        document_title='HOSPITAL INVOICE',
        document_subtitle=f'Invoice No: {invoice.invoice_number} | Type: {invoice.get_bill_type_display()}',
        metadata_rows=[
            ('Patient Name', invoice.patient_name_display),
            ('Patient ID (UHID)', invoice.patient_uhid_display),
            ('Invoice Number', invoice.invoice_number),
            ('Invoice Status', invoice.get_status_display()),
            ('Issued On', timezone.localtime(invoice.created_at).strftime('%d %b %Y, %I:%M %p')),
            ('Admission Ref', invoice.admission.admission_number if invoice.admission else 'Outpatient / Direct'),
        ],
        sections=[
            {
                'heading': 'Itemized Charges',
                'type': 'table',
                'headers': ['Category', 'Description', 'Qty', 'Unit Rate', 'Amount'],
                'rows': item_rows or [['—', 'No charges added', '0', '0.00', '0.00']],
            },
            {
                'heading': 'Bill Summary',
                'type': 'kv',
                'rows': [
                    ('Subtotal', f'{sym} {invoice.subtotal:.2f}'),
                    ('Discount', f'{sym} {invoice.discount_amount:.2f}' + (f' ({invoice.discount_reason})' if invoice.discount_reason else '')),
                    (f'Tax ({invoice.tax_percent:.2f}%)', f'{sym} {invoice.tax_amount:.2f}'),
                    ('Total Payable', f'{sym} {invoice.total_amount:.2f}'),
                    ('Paid Amount', f'{sym} {invoice.paid_amount:.2f}'),
                    ('Refunded Amount', f'{sym} {invoice.refunded_amount:.2f}'),
                    ('Balance Due', f'{sym} {invoice.balance_due:.2f}'),
                ],
            },
        ],
    )


def generate_payment_receipt_pdf(receipt: PaymentReceipt) -> str:
    payment = receipt.payment
    invoice = payment.invoice
    hospital = HospitalSettings.get_solo()
    sym = hospital.currency_symbol
    return render_hospital_pdf(
        subfolder='receipts',
        filename=f'{receipt.receipt_number}.pdf',
        document_title='OFFICIAL PAYMENT RECEIPT',
        document_subtitle=f'Receipt No: {receipt.receipt_number}',
        metadata_rows=[
            ('Patient Name', payment.patient_name_display),
            ('Patient ID (UHID)', payment.patient_uhid_display),
            ('Transaction ID', payment.transaction_id),
            ('Invoice Number', invoice.invoice_number),
            ('Payment Date', timezone.localtime(payment.payment_date).strftime('%d %b %Y, %I:%M %p')),
            ('Payment Method', payment.get_payment_method_display()),
        ],
        sections=[
            {
                'heading': 'Transaction Details',
                'type': 'kv',
                'rows': [
                    ('Payment Type', payment.get_payment_type_display()),
                    ('Amount Received', f'{sym} {payment.amount:.2f}'),
                    ('Status', payment.get_status_display()),
                    ('Gateway Order / Ref', payment.gateway_payment_id or payment.gateway_order_id or 'Desk Collection'),
                    ('Invoice Total', f'{sym} {invoice.total_amount:.2f}'),
                    ('Remaining Balance', f'{sym} {invoice.balance_due:.2f}'),
                ],
            }
        ],
    )


def _get_or_create_open_invoice_for_admission(admission, actor=None) -> Invoice:
    inv = Invoice.objects.filter(admission=admission).exclude(status=Invoice.Status.CANCELLED).order_by('-created_at').first()
    if inv:
        return inv
    hospital = HospitalSettings.get_solo()
    return Invoice.objects.create(
        patient=admission.patient,
        admission=admission,
        bill_type=Invoice.BillType.IPD,
        tax_percent=hospital.tax_rate_percent,
        created_by=actor,
    )


@transaction.atomic
def ensure_admission_invoice_and_fee(admission, actor=None) -> Invoice:
    inv = _get_or_create_open_invoice_for_admission(admission, actor=actor)
    ref = f'ADM-{admission.id}'
    if not inv.items.filter(reference_id=ref).exists():
        InvoiceItem.objects.create(
            invoice=inv,
            charge_type=InvoiceItem.ChargeType.ADMISSION,
            description=f'Inpatient Admission Fee ({admission.admission_number})',
            quantity=Decimal('1.00'),
            unit_price=admission.admission_fee,
            reference_id=ref,
        )
    inv.recalculate_totals()
    inv.pdf_path = generate_invoice_pdf(inv)
    inv.save(update_fields=['pdf_path'])
    return inv


@transaction.atomic
def finalize_admission_stay_charges(admission, discharge_dt, actor=None) -> Invoice:
    inv = ensure_admission_invoice_and_fee(admission, actor=actor)
    stay_seconds = max(1, (discharge_dt - admission.admission_datetime).total_seconds())
    stay_days = Decimal(max(1, math.ceil(stay_seconds / 86400)))

    room_ref = f'STAY-ROOM-{admission.id}'
    bed_ref = f'STAY-BED-{admission.id}'
    cat = admission.room.category

    if not inv.items.filter(reference_id=room_ref).exists():
        InvoiceItem.objects.create(
            invoice=inv,
            charge_type=InvoiceItem.ChargeType.ROOM,
            description=f'Room Charge ({admission.room.room_number} - {cat.name})',
            quantity=stay_days,
            unit_price=cat.daily_room_charge,
            reference_id=room_ref,
        )
    if not inv.items.filter(reference_id=bed_ref).exists():
        InvoiceItem.objects.create(
            invoice=inv,
            charge_type=InvoiceItem.ChargeType.BED,
            description=f'Bed Charge ({admission.bed.bed_identifier})',
            quantity=stay_days,
            unit_price=cat.daily_bed_charge,
            reference_id=bed_ref,
        )

    inv.recalculate_totals()
    inv.pdf_path = generate_invoice_pdf(inv)
    inv.save(update_fields=['pdf_path'])
    return inv


@transaction.atomic
def ensure_appointment_consultation_invoice(appointment, actor=None) -> Invoice:
    inv = Invoice.objects.filter(appointment=appointment).exclude(status=Invoice.Status.CANCELLED).first()
    if not inv:
        hospital = HospitalSettings.get_solo()
        inv = Invoice.objects.create(
            patient=appointment.patient,
            appointment=appointment,
            bill_type=Invoice.BillType.OPD,
            tax_percent=hospital.tax_rate_percent,
            created_by=actor,
        )
    ref = f'APT-{appointment.id}'
    if not inv.items.filter(reference_id=ref).exists():
        InvoiceItem.objects.create(
            invoice=inv,
            charge_type=InvoiceItem.ChargeType.CONSULTATION,
            description=f'Consultation - Dr. {appointment.doctor.user.full_name} ({appointment.appointment_number})',
            quantity=Decimal('1.00'),
            unit_price=appointment.doctor.consultation_fee,
            reference_id=ref,
        )
    inv.recalculate_totals()
    inv.pdf_path = generate_invoice_pdf(inv)
    inv.save(update_fields=['pdf_path'])
    return inv


@transaction.atomic
def add_lab_charge_to_invoice(lab_request, actor=None) -> Invoice:
    if lab_request.admission_id:
        inv = _get_or_create_open_invoice_for_admission(lab_request.admission, actor=actor)
    else:
        hospital = HospitalSettings.get_solo()
        inv = (
            Invoice.objects.filter(
                patient=lab_request.patient,
                bill_type=Invoice.BillType.LAB,
                status__in=[Invoice.Status.PENDING, Invoice.Status.PARTIAL],
            )
            .order_by('-created_at')
            .first()
        )
        if not inv:
            inv = Invoice.objects.create(
                patient=lab_request.patient,
                bill_type=Invoice.BillType.LAB,
                tax_percent=hospital.tax_rate_percent,
                created_by=actor,
            )

    ref = f'LAB-{lab_request.id}'
    if not inv.items.filter(reference_id=ref).exists():
        InvoiceItem.objects.create(
            invoice=inv,
            charge_type=InvoiceItem.ChargeType.LABORATORY,
            description=f'Lab Test: {lab_request.test.name} ({lab_request.request_number})',
            quantity=Decimal('1.00'),
            unit_price=lab_request.test.price,
            reference_id=ref,
        )
    inv.recalculate_totals()
    inv.pdf_path = generate_invoice_pdf(inv)
    inv.save(update_fields=['pdf_path'])
    return inv


@transaction.atomic
def add_pharmacy_charge_to_invoice(dispense, actor=None) -> Invoice:
    from admissions.models import Admission
    active_adm = Admission.objects.filter(patient=dispense.patient, status=Admission.Status.ACTIVE).first()
    if active_adm:
        inv = _get_or_create_open_invoice_for_admission(active_adm, actor=actor)
    else:
        hospital = HospitalSettings.get_solo()
        inv = Invoice.objects.create(
            patient=dispense.patient,
            bill_type=Invoice.BillType.PHARMACY,
            tax_percent=hospital.tax_rate_percent,
            created_by=actor,
        )

    ref = f'PHM-{dispense.id}'
    if not inv.items.filter(reference_id=ref).exists():
        InvoiceItem.objects.create(
            invoice=inv,
            charge_type=InvoiceItem.ChargeType.PHARMACY,
            description=f'Pharmacy Dispense ({dispense.dispense_number})',
            quantity=Decimal('1.00'),
            unit_price=dispense.total_amount,
            reference_id=ref,
        )
    inv.recalculate_totals()
    inv.pdf_path = generate_invoice_pdf(inv)
    inv.save(update_fields=['pdf_path'])
    return inv


def compute_gateway_signature(order_id: str, gateway_payment_id: str, amount: Decimal) -> str:
    """Server-side HMAC-SHA256 gateway verification signature."""
    payload = f'{order_id}|{gateway_payment_id}|{amount:.2f}'.encode('utf-8')
    secret = settings.PAYMENT_GATEWAY_SECRET.encode('utf-8')
    return hmac.new(secret, payload, hashlib.sha256).hexdigest()


def verify_gateway_signature(order_id: str, gateway_payment_id: str, amount: Decimal, provided_signature: str) -> bool:
    expected = compute_gateway_signature(order_id, gateway_payment_id, amount)
    return hmac.compare_digest(expected, (provided_signature or '').strip())


def finalize_verified_payment(payment: Payment) -> PaymentReceipt:
    """Mark a payment verified inside a transaction, recalculate invoice, issue PDF receipt, and send email."""
    invoice = payment.invoice
    payment.status = Payment.Status.VERIFIED
    payment.payment_date = timezone.now()
    payment.save(update_fields=['status', 'payment_date', 'gateway_payment_id', 'gateway_signature', 'updated_at'])

    invoice.recalculate_totals()
    invoice.pdf_path = generate_invoice_pdf(invoice)
    invoice.save(update_fields=['pdf_path'])

    receipt, _ = PaymentReceipt.objects.get_or_create(payment=payment)
    receipt.pdf_path = generate_payment_receipt_pdf(receipt)
    receipt.save(update_fields=['pdf_path'])

    hospital = HospitalSettings.get_solo()
    if payment.patient is not None:
        enqueue_email(
            recipient_email=payment.patient.email,
            recipient_name=payment.patient.full_name,
            patient=payment.patient,
            reference_number=receipt.receipt_number,
            event_type=EmailNotification.EventType.PAYMENT_RECEIPT,
            subject=f'Payment Receipt - {receipt.receipt_number}',
            heading='Payment Confirmation & Receipt',
            intro='Thank you. Your payment has been verified and recorded against your hospital invoice.',
            details=[
                ('Receipt Number', receipt.receipt_number),
                ('Transaction ID', payment.transaction_id),
                ('Invoice Number', invoice.invoice_number),
                ('Amount Paid', f'{hospital.currency_symbol} {payment.amount:.2f}'),
                ('Payment Method', payment.get_payment_method_display()),
                ('Remaining Balance', f'{hospital.currency_symbol} {invoice.balance_due:.2f}'),
            ],
            attachment_path=receipt.pdf_path,
            attachment_filename=f'{receipt.receipt_number}.pdf',
        )
    return receipt

"""Serializers for invoices, itemized charges, payments, gateway initiation/verification, refunds, and expenses."""

import secrets
from decimal import Decimal
from django.db import transaction
from django.utils import timezone
from rest_framework import serializers

from accounts.models import HospitalSettings
from notifications.models import EmailNotification
from notifications.services import enqueue_email
from .models import HospitalExpense, Invoice, InvoiceItem, Payment, PaymentReceipt, Refund
from .services import (
    compute_gateway_signature,
    finalize_verified_payment,
    generate_invoice_pdf,
    verify_gateway_signature,
)


class InvoiceItemSerializer(serializers.ModelSerializer):
    charge_type_display = serializers.CharField(source='get_charge_type_display', read_only=True)

    class Meta:
        model = InvoiceItem
        fields = [
            'id',
            'charge_type',
            'charge_type_display',
            'description',
            'quantity',
            'unit_price',
            'total_price',
            'reference_id',
            'created_at',
        ]
        read_only_fields = ['id', 'total_price', 'created_at']


class PaymentReceiptSerializer(serializers.ModelSerializer):
    class Meta:
        model = PaymentReceipt
        fields = ['id', 'receipt_number', 'issued_at']
        read_only_fields = fields


class RefundSerializer(serializers.ModelSerializer):
    authorized_by_name = serializers.CharField(source='authorized_by.full_name', read_only=True)

    class Meta:
        model = Refund
        fields = [
            'id',
            'refund_number',
            'payment',
            'invoice',
            'amount',
            'reason',
            'status',
            'authorized_by',
            'authorized_by_name',
            'processed_at',
        ]
        read_only_fields = fields


class PaymentSerializer(serializers.ModelSerializer):
    patient_uhid = serializers.CharField(source='patient_uhid_display', read_only=True)
    patient_name = serializers.CharField(source='patient_name_display', read_only=True)
    invoice_number = serializers.CharField(source='invoice.invoice_number', read_only=True)
    collected_by_name = serializers.CharField(source='collected_by.full_name', read_only=True)
    receipt = PaymentReceiptSerializer(read_only=True)
    refunds = RefundSerializer(many=True, read_only=True)

    class Meta:
        model = Payment
        fields = [
            'id',
            'transaction_id',
            'invoice',
            'invoice_number',
            'patient',
            'patient_uhid',
            'patient_name',
            'amount',
            'payment_type',
            'payment_method',
            'status',
            'gateway_order_id',
            'gateway_payment_id',
            'collected_by',
            'collected_by_name',
            'payment_date',
            'notes',
            'receipt',
            'refunds',
            'created_at',
        ]
        read_only_fields = [
            'id',
            'transaction_id',
            'patient',
            'status',
            'gateway_order_id',
            'gateway_payment_id',
            'collected_by',
            'payment_date',
            'receipt',
            'refunds',
            'created_at',
        ]


class InvoiceSerializer(serializers.ModelSerializer):
    patient_uhid = serializers.CharField(source='patient_uhid_display', read_only=True)
    patient_name = serializers.CharField(source='patient_name_display', read_only=True)
    admission_number = serializers.CharField(source='admission.admission_number', read_only=True)
    appointment_number = serializers.CharField(source='appointment.appointment_number', read_only=True)
    items = InvoiceItemSerializer(many=True, required=False)
    payments = PaymentSerializer(many=True, read_only=True)
    refunds = RefundSerializer(many=True, read_only=True)

    class Meta:
        model = Invoice
        fields = [
            'id',
            'invoice_number',
            'patient',
            'patient_uhid',
            'patient_name',
            'admission',
            'admission_number',
            'appointment',
            'appointment_number',
            'bill_type',
            'subtotal',
            'discount_amount',
            'discount_reason',
            'discount_authorized_by',
            'tax_percent',
            'tax_amount',
            'total_amount',
            'paid_amount',
            'refunded_amount',
            'balance_due',
            'status',
            'due_date',
            'items',
            'payments',
            'refunds',
            'created_at',
            'updated_at',
        ]
        extra_kwargs = {
            'patient': {'required': True, 'allow_null': False},
        }
        read_only_fields = [
            'id',
            'invoice_number',
            'subtotal',
            'discount_amount',
            'discount_reason',
            'discount_authorized_by',
            'tax_amount',
            'total_amount',
            'paid_amount',
            'refunded_amount',
            'balance_due',
            'status',
            'payments',
            'refunds',
            'created_at',
            'updated_at',
        ]
        extra_kwargs = {
            'patient': {'required': True, 'allow_null': False},
        }

    @transaction.atomic
    def create(self, validated_data):
        items_data = validated_data.pop('items', [])
        request = self.context['request']
        hospital = HospitalSettings.get_solo()
        validated_data.setdefault('tax_percent', hospital.tax_rate_percent)
        invoice = Invoice.objects.create(created_by=request.user, **validated_data)
        for item in items_data:
            InvoiceItem.objects.create(invoice=invoice, **item)
        invoice.recalculate_totals()
        invoice.pdf_path = generate_invoice_pdf(invoice)
        invoice.save(update_fields=['pdf_path'])
        return invoice


class ApplyDiscountSerializer(serializers.Serializer):
    discount_amount = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal('0.00'))
    discount_reason = serializers.CharField(max_length=255)


class RecordOfflinePaymentSerializer(serializers.Serializer):
    invoice = serializers.PrimaryKeyRelatedField(queryset=Invoice.objects.all())
    amount = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal('0.01'))
    payment_type = serializers.ChoiceField(choices=Payment.PaymentType.choices, default=Payment.PaymentType.FINAL)
    payment_method = serializers.ChoiceField(
        choices=[
            Payment.PaymentMethod.CASH,
            Payment.PaymentMethod.UPI,
            Payment.PaymentMethod.CARD,
        ]
    )
    notes = serializers.CharField(required=False, allow_blank=True, default='')

    def validate(self, attrs):
        invoice = attrs['invoice']
        if invoice.status in {Invoice.Status.CANCELLED, Invoice.Status.REFUNDED}:
            raise serializers.ValidationError({'invoice': 'Cannot collect payment on a cancelled or refunded invoice.'})
        if attrs['payment_type'] != Payment.PaymentType.ADVANCE and invoice.balance_due > Decimal('0.00'):
            if attrs['amount'] > invoice.balance_due:
                raise serializers.ValidationError({'amount': f'Amount exceeds current balance due ({invoice.balance_due:.2f}).'})
        return attrs

    def create(self, validated_data):
        request = self.context['request']
        invoice = validated_data['invoice']
        with transaction.atomic():
            payment = Payment.objects.create(
                invoice=invoice,
                patient=invoice.patient,
                amount=validated_data['amount'],
                payment_type=validated_data['payment_type'],
                payment_method=validated_data['payment_method'],
                status=Payment.Status.INITIATED,
                collected_by=request.user,
                notes=validated_data.get('notes', ''),
            )
            finalize_verified_payment(payment)
        return payment


class InitiateOnlinePaymentSerializer(serializers.Serializer):
    invoice = serializers.PrimaryKeyRelatedField(queryset=Invoice.objects.all())
    amount = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal('0.01'))
    payment_type = serializers.ChoiceField(choices=Payment.PaymentType.choices, default=Payment.PaymentType.FINAL)

    def validate(self, attrs):
        request = self.context['request']
        invoice = attrs['invoice']
        if request.user.is_patient and (not invoice.patient or invoice.patient.user_id != request.user.id):
            raise serializers.ValidationError('You can only pay your own hospital invoices.')
        if invoice.status in {Invoice.Status.CANCELLED, Invoice.Status.PAID}:
            raise serializers.ValidationError({'invoice': 'Invoice is already paid or cancelled.'})
        if attrs['amount'] > invoice.balance_due and attrs['payment_type'] != Payment.PaymentType.ADVANCE:
            raise serializers.ValidationError({'amount': f'Amount exceeds remaining balance ({invoice.balance_due:.2f}).'})
        return attrs

    def create(self, validated_data):
        invoice = validated_data['invoice']
        order_id = f'ORD-{timezone.localdate():%Y%m%d}-{secrets.token_hex(5).upper()}'
        payment = Payment.objects.create(
            invoice=invoice,
            patient=invoice.patient,
            amount=validated_data['amount'],
            payment_type=validated_data['payment_type'],
            payment_method=Payment.PaymentMethod.ONLINE,
            status=Payment.Status.INITIATED,
            gateway_order_id=order_id,
        )
        return payment


class VerifyOnlinePaymentSerializer(serializers.Serializer):
    gateway_order_id = serializers.CharField(max_length=80)
    gateway_payment_id = serializers.CharField(max_length=80)
    gateway_signature = serializers.CharField(max_length=256)


class ProcessRefundSerializer(serializers.Serializer):
    amount = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal('0.01'))
    reason = serializers.CharField(max_length=500)


class HospitalExpenseSerializer(serializers.ModelSerializer):
    recorded_by_name = serializers.CharField(source='recorded_by.full_name', read_only=True)

    class Meta:
        model = HospitalExpense
        fields = [
            'id',
            'expense_number',
            'category',
            'title',
            'amount',
            'expense_date',
            'notes',
            'recorded_by',
            'recorded_by_name',
            'created_at',
        ]
        read_only_fields = ['id', 'expense_number', 'recorded_by', 'created_at']

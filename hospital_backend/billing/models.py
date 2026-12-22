"""Billing, invoice items, payments, receipts, refunds, and hospital expense models."""

import secrets
import uuid
from decimal import Decimal
from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone

from accounts.models import TimeStampedModel
from admissions.models import Admission, _next_sequence_code
from appointments.models import Appointment
from patients.models import PatientProfile


class Invoice(TimeStampedModel):
    class BillType(models.TextChoices):
        OPD = 'OPD', 'Outpatient / Consultation'
        IPD = 'IPD', 'Inpatient / Admission'
        LAB = 'LAB', 'Laboratory'
        PHARMACY = 'PHARMACY', 'Pharmacy'
        GENERAL = 'GENERAL', 'General'

    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        PARTIAL = 'PARTIAL', 'Partially Paid'
        PAID = 'PAID', 'Paid'
        REFUNDED = 'REFUNDED', 'Refunded'
        CANCELLED = 'CANCELLED', 'Cancelled'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    invoice_number = models.CharField(max_length=30, unique=True, blank=True, db_index=True)
    patient = models.ForeignKey(
        PatientProfile,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='invoices',
    )
    patient_uhid_snapshot = models.CharField(max_length=20, blank=True, default='', db_index=True)
    patient_name_snapshot = models.CharField(max_length=150, blank=True, default='')
    admission = models.ForeignKey(
        Admission,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='invoices',
    )
    appointment = models.ForeignKey(
        Appointment,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='invoices',
    )
    bill_type = models.CharField(max_length=20, choices=BillType.choices, default=BillType.GENERAL)

    subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    discount_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal('0.00'),
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    discount_reason = models.CharField(max_length=255, blank=True, default='')
    discount_authorized_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='authorized_discounts',
    )
    tax_percent = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('0.00'))
    tax_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    total_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    paid_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    refunded_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    balance_due = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))

    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING, db_index=True)
    due_date = models.DateField(null=True, blank=True)
    pdf_path = models.CharField(max_length=500, blank=True, default='')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='created_invoices',
    )

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['patient', 'status']),
        ]

    def recalculate_totals(self, save: bool = True):
        subtotal = sum((item.total_price for item in self.items.all()), Decimal('0.00')).quantize(Decimal('0.01'))
        discount = min(self.discount_amount, subtotal)
        taxable = max(Decimal('0.00'), subtotal - discount)
        tax_amount = (taxable * (self.tax_percent or Decimal('0.00')) / Decimal('100')).quantize(Decimal('0.01'))
        total = (taxable + tax_amount).quantize(Decimal('0.01'))

        verified_paid = sum(
            (p.amount for p in self.payments.filter(status__in=[Payment.Status.VERIFIED, Payment.Status.REFUNDED])),
            Decimal('0.00'),
        ).quantize(Decimal('0.01'))
        refunded = sum(
            (r.amount for r in self.refunds.filter(status=Refund.Status.PROCESSED)),
            Decimal('0.00'),
        ).quantize(Decimal('0.01'))

        net_paid = max(Decimal('0.00'), verified_paid - refunded)
        balance = max(Decimal('0.00'), total - net_paid).quantize(Decimal('0.01'))

        self.subtotal = subtotal
        self.discount_amount = discount
        self.tax_amount = tax_amount
        self.total_amount = total
        self.paid_amount = verified_paid
        self.refunded_amount = refunded
        self.balance_due = balance

        if self.status != self.Status.CANCELLED:
            if refunded > Decimal('0.00') and net_paid == Decimal('0.00') and total > Decimal('0.00'):
                self.status = self.Status.REFUNDED
            elif balance <= Decimal('0.00') and total > Decimal('0.00'):
                self.status = self.Status.PAID
            elif net_paid > Decimal('0.00'):
                self.status = self.Status.PARTIAL
            else:
                self.status = self.Status.PENDING

        if save:
            self.save()

    @property
    def patient_uhid_display(self) -> str:
        if self.patient is not None:
            return self.patient.uhid
        return self.patient_uhid_snapshot or 'ARCHIVED'

    @property
    def patient_name_display(self) -> str:
        if self.patient is not None:
            return self.patient.full_name
        return self.patient_name_snapshot or 'Deleted Patient'

    def save(self, *args, **kwargs):
        if not self.invoice_number:
            self.invoice_number = _next_sequence_code(Invoice, 'invoice_number', 'INV')
        if self.patient is not None:
            self.patient_uhid_snapshot = self.patient.uhid
            self.patient_name_snapshot = self.patient.full_name
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f'{self.invoice_number} - {self.patient_uhid_display} ({self.status})'


class InvoiceItem(TimeStampedModel):
    class ChargeType(models.TextChoices):
        CONSULTATION = 'CONSULTATION', 'Consultation Charge'
        ADMISSION = 'ADMISSION', 'Admission Charge'
        ROOM = 'ROOM', 'Room Charge'
        BED = 'BED', 'Bed Charge'
        LABORATORY = 'LABORATORY', 'Laboratory Charge'
        PHARMACY = 'PHARMACY', 'Pharmacy Charge'
        OTHER = 'OTHER', 'Other Treatment Charge'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name='items')
    charge_type = models.CharField(max_length=20, choices=ChargeType.choices, default=ChargeType.OTHER)
    description = models.CharField(max_length=255)
    quantity = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal('1.00'),
        validators=[MinValueValidator(Decimal('0.01'))],
    )
    unit_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    total_price = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    reference_id = models.CharField(max_length=100, blank=True, default='', db_index=True)

    class Meta:
        ordering = ['created_at']

    def save(self, *args, **kwargs):
        self.total_price = (Decimal(self.quantity) * Decimal(self.unit_price)).quantize(Decimal('0.01'))
        super().save(*args, **kwargs)


class Payment(TimeStampedModel):
    class PaymentType(models.TextChoices):
        ADVANCE = 'ADVANCE', 'Advance Payment'
        PARTIAL = 'PARTIAL', 'Partial Payment'
        FINAL = 'FINAL', 'Final Settlement'

    class PaymentMethod(models.TextChoices):
        CASH = 'CASH', 'Cash'
        UPI = 'UPI', 'UPI'
        CARD = 'CARD', 'Debit/Credit Card'
        ONLINE = 'ONLINE', 'Online Payment'

    class Status(models.TextChoices):
        INITIATED = 'INITIATED', 'Initiated (Awaiting Verification)'
        VERIFIED = 'VERIFIED', 'Verified / Successful'
        FAILED = 'FAILED', 'Failed'
        REFUNDED = 'REFUNDED', 'Refunded'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    transaction_id = models.CharField(max_length=60, unique=True, blank=True, db_index=True)
    invoice = models.ForeignKey(Invoice, on_delete=models.PROTECT, related_name='payments')
    patient = models.ForeignKey(
        PatientProfile,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='payments',
    )
    patient_uhid_snapshot = models.CharField(max_length=20, blank=True, default='', db_index=True)
    patient_name_snapshot = models.CharField(max_length=150, blank=True, default='')
    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
    )
    payment_type = models.CharField(max_length=15, choices=PaymentType.choices, default=PaymentType.FINAL)
    payment_method = models.CharField(max_length=15, choices=PaymentMethod.choices, default=PaymentMethod.CASH)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.INITIATED, db_index=True)

    gateway_order_id = models.CharField(max_length=80, blank=True, default='', db_index=True)
    gateway_payment_id = models.CharField(max_length=80, blank=True, default='')
    gateway_signature = models.CharField(max_length=256, blank=True, default='')

    collected_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='collected_payments',
    )
    payment_date = models.DateTimeField(default=timezone.now, db_index=True)
    notes = models.TextField(blank=True, default='')

    class Meta:
        ordering = ['-payment_date']

    @property
    def patient_uhid_display(self) -> str:
        if self.patient is not None:
            return self.patient.uhid
        return self.patient_uhid_snapshot or 'ARCHIVED'

    @property
    def patient_name_display(self) -> str:
        if self.patient is not None:
            return self.patient.full_name
        return self.patient_name_snapshot or 'Deleted Patient'

    def save(self, *args, **kwargs):
        if not self.transaction_id:
            stamp = timezone.localdate().strftime('%Y%m%d')
            token = secrets.token_hex(4).upper()
            candidate = f'TXN-{stamp}-{token}'
            while Payment.objects.filter(transaction_id=candidate).exists():
                candidate = f'TXN-{stamp}-{secrets.token_hex(4).upper()}'
            self.transaction_id = candidate
        if self.patient is not None:
            self.patient_uhid_snapshot = self.patient.uhid
            self.patient_name_snapshot = self.patient.full_name
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f'{self.transaction_id} - {self.amount} ({self.status})'


class PaymentReceipt(TimeStampedModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    receipt_number = models.CharField(max_length=30, unique=True, blank=True, db_index=True)
    payment = models.OneToOneField(Payment, on_delete=models.PROTECT, related_name='receipt')
    issued_at = models.DateTimeField(default=timezone.now)
    pdf_path = models.CharField(max_length=500, blank=True, default='')

    class Meta:
        ordering = ['-issued_at']

    def save(self, *args, **kwargs):
        if not self.receipt_number:
            self.receipt_number = _next_sequence_code(PaymentReceipt, 'receipt_number', 'RCP')
        super().save(*args, **kwargs)


class Refund(TimeStampedModel):
    class Status(models.TextChoices):
        PROCESSED = 'PROCESSED', 'Processed'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    refund_number = models.CharField(max_length=30, unique=True, blank=True, db_index=True)
    payment = models.ForeignKey(Payment, on_delete=models.PROTECT, related_name='refunds')
    invoice = models.ForeignKey(Invoice, on_delete=models.PROTECT, related_name='refunds')
    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
    )
    reason = models.TextField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PROCESSED)
    authorized_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='authorized_refunds',
    )
    processed_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ['-processed_at']

    def save(self, *args, **kwargs):
        if not self.refund_number:
            self.refund_number = _next_sequence_code(Refund, 'refund_number', 'REF')
        super().save(*args, **kwargs)


class HospitalExpense(TimeStampedModel):
    class Category(models.TextChoices):
        SALARIES = 'SALARIES', 'Staff Salaries'
        EQUIPMENT = 'EQUIPMENT', 'Medical Equipment'
        UTILITIES = 'UTILITIES', 'Utilities & Power'
        SUPPLIES = 'SUPPLIES', 'Medical Supplies'
        MAINTENANCE = 'MAINTENANCE', 'Facility Maintenance'
        OTHER = 'OTHER', 'Other Operational Expense'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    expense_number = models.CharField(max_length=30, unique=True, blank=True, db_index=True)
    category = models.CharField(max_length=25, choices=Category.choices, default=Category.OTHER)
    title = models.CharField(max_length=150)
    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
    )
    expense_date = models.DateField(default=timezone.localdate, db_index=True)
    notes = models.TextField(blank=True, default='')
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='recorded_expenses',
    )

    class Meta:
        ordering = ['-expense_date', '-created_at']

    def save(self, *args, **kwargs):
        if not self.expense_number:
            self.expense_number = _next_sequence_code(HospitalExpense, 'expense_number', 'EXP')
        super().save(*args, **kwargs)

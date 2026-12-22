from django.contrib import admin
from .models import HospitalExpense, Invoice, InvoiceItem, Payment, PaymentReceipt, Refund


class InvoiceItemInline(admin.TabularInline):
    model = InvoiceItem
    extra = 0

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = ('invoice_number', 'patient', 'bill_type', 'total_amount', 'paid_amount', 'balance_due', 'status')
    list_filter = ('status', 'bill_type')
    search_fields = ('invoice_number', 'patient__uhid', 'patient__full_name')
    inlines = [InvoiceItemInline]

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ('transaction_id', 'patient', 'invoice', 'amount', 'payment_method', 'status', 'payment_date')
    list_filter = ('status', 'payment_method', 'payment_type')

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(PaymentReceipt)
class PaymentReceiptAdmin(admin.ModelAdmin):
    list_display = ('receipt_number', 'payment', 'issued_at')

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Refund)
class RefundAdmin(admin.ModelAdmin):
    list_display = ('refund_number', 'payment', 'amount', 'authorized_by', 'processed_at')

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(HospitalExpense)
class HospitalExpenseAdmin(admin.ModelAdmin):
    list_display = ('expense_number', 'category', 'title', 'amount', 'expense_date')

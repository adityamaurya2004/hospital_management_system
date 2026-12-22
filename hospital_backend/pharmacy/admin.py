from django.contrib import admin
from .models import Medicine, PharmacyDispense


@admin.register(Medicine)
class MedicineAdmin(admin.ModelAdmin):
    list_display = ('code', 'name', 'category', 'unit_price', 'stock_quantity', 'is_active')
    search_fields = ('code', 'name', 'generic_name')


@admin.register(PharmacyDispense)
class PharmacyDispenseAdmin(admin.ModelAdmin):
    list_display = ('dispense_number', 'patient', 'prescription', 'total_amount', 'dispensed_at')

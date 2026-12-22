"""Serializers for pharmacy inventory and atomic medicine dispensing."""

from decimal import Decimal
from django.apps import apps
from django.db import transaction
from django.db.models import F
from rest_framework import serializers

from .models import Medicine, PharmacyDispense


class MedicineSerializer(serializers.ModelSerializer):
    is_low_stock = serializers.SerializerMethodField()

    class Meta:
        model = Medicine
        fields = [
            'id',
            'code',
            'name',
            'generic_name',
            'category',
            'unit',
            'unit_price',
            'stock_quantity',
            'reorder_level',
            'is_low_stock',
            'is_active',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'is_low_stock', 'created_at', 'updated_at']

    def get_is_low_stock(self, obj) -> bool:
        return obj.stock_quantity <= obj.reorder_level


class DispenseItemInputSerializer(serializers.Serializer):
    medicine_id = serializers.UUIDField()
    quantity = serializers.IntegerField(min_value=1)


class PharmacyDispenseSerializer(serializers.ModelSerializer):
    patient_uhid = serializers.CharField(source='patient.uhid', read_only=True)
    patient_name = serializers.CharField(source='patient.full_name', read_only=True)
    prescription_number = serializers.CharField(source='prescription.prescription_number', read_only=True)
    dispensed_by_name = serializers.CharField(source='dispensed_by.full_name', read_only=True)
    dispense_items = DispenseItemInputSerializer(many=True, write_only=True)

    class Meta:
        model = PharmacyDispense
        fields = [
            'id',
            'dispense_number',
            'prescription',
            'prescription_number',
            'patient',
            'patient_uhid',
            'patient_name',
            'dispensed_by',
            'dispensed_by_name',
            'items',
            'total_amount',
            'notes',
            'dispensed_at',
            'dispense_items',
        ]
        read_only_fields = ['id', 'dispense_number', 'patient', 'dispensed_by', 'items', 'total_amount', 'dispensed_at']

    def create(self, validated_data):
        dispense_items = validated_data.pop('dispense_items', [])
        if not dispense_items:
            raise serializers.ValidationError({'dispense_items': 'At least one medicine item is required.'})

        request = self.context['request']
        prescription = validated_data['prescription']
        patient = prescription.patient

        with transaction.atomic():
            line_records = []
            total_amount = Decimal('0.00')
            for item in dispense_items:
                med = Medicine.objects.filter(pk=item['medicine_id'], is_active=True).first()
                if not med:
                    raise serializers.ValidationError({'dispense_items': f"Medicine {item['medicine_id']} not found or inactive."})

                qty = item['quantity']
                updated = Medicine.objects.filter(pk=med.pk, stock_quantity__gte=qty).update(
                    stock_quantity=F('stock_quantity') - qty
                )
                if updated != 1:
                    raise serializers.ValidationError({'dispense_items': f'Insufficient stock for {med.name}.'})

                line_total = (med.unit_price * Decimal(qty)).quantize(Decimal('0.01'))
                total_amount += line_total
                line_records.append({
                    'medicine_id': str(med.id),
                    'code': med.code,
                    'name': med.name,
                    'quantity': qty,
                    'unit_price': str(med.unit_price),
                    'line_total': str(line_total),
                })

            dispense = PharmacyDispense.objects.create(
                prescription=prescription,
                patient=patient,
                dispensed_by=request.user,
                items=line_records,
                total_amount=total_amount,
                notes=validated_data.get('notes', ''),
            )
            if apps.is_installed('billing') and total_amount > Decimal('0.00'):
                from billing.services import add_pharmacy_charge_to_invoice
                add_pharmacy_charge_to_invoice(dispense, actor=request.user)
        return dispense

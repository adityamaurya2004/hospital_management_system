"""Serializers for hospital departments."""

from rest_framework import serializers
from .models import Department


class DepartmentSerializer(serializers.ModelSerializer):
    active_doctors_count = serializers.SerializerMethodField()

    class Meta:
        model = Department
        fields = [
            'id',
            'name',
            'code',
            'description',
            'floor',
            'phone_extension',
            'is_active',
            'active_doctors_count',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'active_doctors_count', 'created_at', 'updated_at']

    def get_active_doctors_count(self, obj) -> int:
        if hasattr(obj, '_active_doctors_count'):
            return obj._active_doctors_count
        return obj.doctors.filter(is_available=True, user__is_active=True).count()

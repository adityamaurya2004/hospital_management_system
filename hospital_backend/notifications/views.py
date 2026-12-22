"""Serializers and views for viewing email notification audit logs."""

from rest_framework import serializers, viewsets
from accounts.permissions import IsHospitalAdminOrSuperAdmin
from .models import EmailNotification


class EmailNotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = EmailNotification
        fields = [
            'id',
            'recipient_email',
            'patient_uhid',
            'reference_number',
            'event_type',
            'subject',
            'status',
            'attempts',
            'last_error',
            'sent_at',
            'created_at',
        ]
        read_only_fields = fields


class EmailNotificationViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = EmailNotificationSerializer
    permission_classes = [IsHospitalAdminOrSuperAdmin]

    def get_queryset(self):
        qs = EmailNotification.objects.all()
        status_filter = self.request.query_params.get('status')
        event_type = self.request.query_params.get('event_type')
        uhid = self.request.query_params.get('patient_uhid')
        if status_filter:
            qs = qs.filter(status=status_filter)
        if event_type:
            qs = qs.filter(event_type=event_type)
        if uhid:
            qs = qs.filter(patient_uhid__iexact=uhid.strip())
        return qs

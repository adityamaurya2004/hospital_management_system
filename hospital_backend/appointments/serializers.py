"""Serializers and slot validation for hospital appointments."""

from datetime import datetime
from django.apps import apps
from django.db import transaction
from rest_framework import serializers

from doctors.models import get_doctor_available_slots
from notifications.models import EmailNotification
from notifications.services import enqueue_email
from .models import Appointment


def _find_matching_available_slot(doctor, target_date, start_time):
    slots = get_doctor_available_slots(doctor, target_date)
    start_str = start_time.strftime('%H:%M')
    for slot in slots:
        if slot['start_time'] == start_str:
            if not slot['is_available']:
                raise serializers.ValidationError({'start_time': 'Selected appointment slot is already full.'})
            return datetime.strptime(slot['end_time'], '%H:%M').time()
    raise serializers.ValidationError({'start_time': 'Selected time is not an available slot for this doctor on the chosen date.'})


def send_appointment_email(appointment: Appointment, event_type: str, heading: str, intro: str, subject_prefix: str):
    enqueue_email(
        recipient_email=appointment.patient.email,
        recipient_name=appointment.patient.full_name,
        patient=appointment.patient,
        reference_number=appointment.appointment_number,
        event_type=event_type,
        subject=f'{subject_prefix} - {appointment.appointment_number}',
        heading=heading,
        intro=intro,
        details=[
            ('Appointment No', appointment.appointment_number),
            ('Department', appointment.department.name),
            ('Doctor', f'Dr. {appointment.doctor.user.full_name}'),
            ('Appointment Date', appointment.appointment_date.strftime('%d %b %Y')),
            ('Time Slot', f'{appointment.start_time.strftime("%I:%M %p")} - {appointment.end_time.strftime("%I:%M %p")}'),
            ('Status', appointment.get_status_display()),
        ],
    )


class AppointmentSerializer(serializers.ModelSerializer):
    patient_uhid = serializers.CharField(source='patient.uhid', read_only=True)
    patient_name = serializers.CharField(source='patient.full_name', read_only=True)
    patient_mobile = serializers.CharField(source='patient.mobile_number', read_only=True)
    department_name = serializers.CharField(source='department.name', read_only=True)
    doctor_name = serializers.CharField(source='doctor.user.full_name', read_only=True)
    doctor_specialization = serializers.CharField(source='doctor.specialization', read_only=True)
    consultation_fee = serializers.DecimalField(
        source='doctor.consultation_fee',
        max_digits=10,
        decimal_places=2,
        read_only=True,
    )

    class Meta:
        model = Appointment
        fields = [
            'id',
            'appointment_number',
            'patient',
            'patient_uhid',
            'patient_name',
            'patient_mobile',
            'department',
            'department_name',
            'doctor',
            'doctor_name',
            'doctor_specialization',
            'consultation_fee',
            'appointment_date',
            'start_time',
            'end_time',
            'status',
            'booking_source',
            'reason',
            'notes',
            'cancellation_reason',
            'rescheduled_from',
            'created_at',
            'updated_at',
        ]
        read_only_fields = [
            'id',
            'appointment_number',
            'end_time',
            'status',
            'cancellation_reason',
            'rescheduled_from',
            'created_at',
            'updated_at',
        ]
        extra_kwargs = {
            'patient': {'required': False},
        }

    def validate(self, attrs):
        request = self.context['request']
        user = request.user

        if user.is_patient:
            patient_profile = getattr(user, 'patient_profile', None)
            if not patient_profile or patient_profile.is_deleted:
                raise serializers.ValidationError('Patient profile is required to book an appointment.')
            attrs['patient'] = patient_profile
            attrs['booking_source'] = Appointment.BookingSource.PATIENT_PORTAL
        elif not attrs.get('patient'):
            raise serializers.ValidationError({'patient': 'Patient is required.'})

        doctor = attrs.get('doctor')
        department = attrs.get('department')
        if doctor and department and doctor.department_id != department.id:
            raise serializers.ValidationError({'doctor': 'Selected doctor does not belong to the chosen department.'})

        return attrs

    def create(self, validated_data):
        request = self.context['request']
        doctor = validated_data['doctor']
        appt_date = validated_data['appointment_date']
        start_time = validated_data['start_time']

        with transaction.atomic():
            end_time = _find_matching_available_slot(doctor, appt_date, start_time)
            validated_data['end_time'] = end_time
            validated_data['created_by'] = request.user

            # Receptionist/Admin can confirm immediately if desired; patient bookings start PENDING
            auto_confirm = bool(
                not request.user.is_patient
                and self.context.get('confirm_on_create', False)
            )
            validated_data['status'] = (
                Appointment.Status.CONFIRMED if auto_confirm else Appointment.Status.PENDING
            )
            appointment = Appointment.objects.create(**validated_data)

            if auto_confirm and apps.is_installed('billing'):
                from billing.services import ensure_appointment_consultation_invoice
                ensure_appointment_consultation_invoice(appointment, actor=request.user)

        if appointment.status == Appointment.Status.CONFIRMED:
            send_appointment_email(
                appointment,
                EmailNotification.EventType.APPOINTMENT_CONFIRMED,
                'Appointment Confirmed',
                'Your doctor appointment has been booked and confirmed.',
                'Appointment Confirmed',
            )
        else:
            send_appointment_email(
                appointment,
                EmailNotification.EventType.APPOINTMENT_REQUEST,
                'Appointment Request Received',
                'We have received your appointment request. You will receive a confirmation notification once verified by our desk.',
                'Appointment Request Received',
            )
        return appointment


class AppointmentCancelSerializer(serializers.Serializer):
    cancellation_reason = serializers.CharField(max_length=255, required=False, allow_blank=True, default='')


class AppointmentRescheduleSerializer(serializers.Serializer):
    appointment_date = serializers.DateField()
    start_time = serializers.TimeField()
    reason = serializers.CharField(max_length=255, required=False, allow_blank=True, default='')

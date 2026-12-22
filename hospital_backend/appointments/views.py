"""Views for appointment booking, confirmation, cancellation, rescheduling, and history."""

from datetime import datetime, timedelta
from django.apps import apps
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from accounts.models import HospitalSettings
from accounts.permissions import IsPatientRecordOwner, IsReceptionistOrAdmin
from accounts.utils import log_audit_event
from notifications.models import EmailNotification
from .models import Appointment
from .serializers import (
    AppointmentCancelSerializer,
    AppointmentRescheduleSerializer,
    AppointmentSerializer,
    _find_matching_available_slot,
    send_appointment_email,
)


class AppointmentViewSet(viewsets.ModelViewSet):
    """
    - Patient: book own appointments, view own upcoming/history, cancel/reschedule within policy.
    - Receptionist / Admin: view all, create/confirm/cancel/reschedule/mark no-show.
    - Doctor: view assigned appointments, mark completed or no-show.
    """

    serializer_class = AppointmentSerializer
    http_method_names = ['get', 'post', 'head', 'options']

    def get_permissions(self):
        if self.action in {'confirm'}:
            return [IsReceptionistOrAdmin()]
        return [permissions.IsAuthenticated(), IsPatientRecordOwner()]

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        ctx['confirm_on_create'] = bool(self.request.data.get('auto_confirm', False))
        return ctx

    def get_queryset(self):
        user = self.request.user
        qs = Appointment.objects.select_related(
            'patient',
            'department',
            'doctor',
            'doctor__user',
        )
        if user.is_patient:
            qs = qs.filter(patient__user=user)
        elif user.is_doctor:
            qs = qs.filter(doctor__user=user)
        elif not (user.is_super_admin or user.is_hospital_admin or user.is_receptionist):
            return Appointment.objects.none()

        appt_status = self.request.query_params.get('status')
        doctor_id = self.request.query_params.get('doctor')
        department_id = self.request.query_params.get('department')
        appt_date = self.request.query_params.get('date')
        upcoming = self.request.query_params.get('upcoming')
        search = (self.request.query_params.get('search') or '').strip()

        if appt_status:
            qs = qs.filter(status=appt_status)
        if doctor_id:
            qs = qs.filter(doctor_id=doctor_id)
        if department_id:
            qs = qs.filter(department_id=department_id)
        if appt_date:
            qs = qs.filter(appointment_date=appt_date)
        if upcoming == 'true':
            qs = qs.filter(
                appointment_date__gte=timezone.localdate(),
                status__in=[Appointment.Status.PENDING, Appointment.Status.CONFIRMED],
            ).order_by('appointment_date', 'start_time')
        if search:
            qs = qs.filter(
                Q(appointment_number__icontains=search)
                | Q(patient__uhid__icontains=search)
                | Q(patient__full_name__icontains=search)
                | Q(doctor__user__full_name__icontains=search)
            )
        return qs

    def create(self, request, *args, **kwargs):
        user = request.user
        if not (user.is_patient or user.is_receptionist or user.is_hospital_admin or user.is_super_admin):
            raise PermissionDenied('Only patients, receptionists, or admins can book appointments.')
        return super().create(request, *args, **kwargs)

    def perform_create(self, serializer):
        appt = serializer.save()
        log_audit_event(
            request=self.request,
            action='APPOINTMENT_BOOKED',
            resource_type='Appointment',
            resource_id=str(appt.id),
            patient_uhid=appt.patient.uhid,
            details={'status': appt.status, 'source': appt.booking_source},
        )

    @action(detail=True, methods=['post'])
    def confirm(self, request, pk=None):
        appt = self.get_object()
        if appt.status != Appointment.Status.PENDING:
            return Response(
                {'detail': 'Only PENDING appointments can be confirmed.'},
                status=status.HTTP_409_CONFLICT,
            )
        with transaction.atomic():
            appt.status = Appointment.Status.CONFIRMED
            appt.save(update_fields=['status', 'updated_at'])
            if apps.is_installed('billing'):
                from billing.services import ensure_appointment_consultation_invoice
                ensure_appointment_consultation_invoice(appt, actor=request.user)

        send_appointment_email(
            appt,
            EmailNotification.EventType.APPOINTMENT_CONFIRMED,
            'Appointment Confirmed',
            'Your hospital appointment has been confirmed by our reception desk.',
            'Appointment Confirmed',
        )
        log_audit_event(
            request=request,
            action='APPOINTMENT_CONFIRMED',
            resource_type='Appointment',
            resource_id=str(appt.id),
            patient_uhid=appt.patient.uhid,
        )
        return Response(AppointmentSerializer(appt).data)

    @action(detail=True, methods=['post'])
    def complete(self, request, pk=None):
        appt = self.get_object()
        user = request.user
        if not (
            user.is_receptionist
            or user.is_hospital_admin
            or user.is_super_admin
            or (user.is_doctor and appt.doctor.user_id == user.id)
        ):
            raise PermissionDenied('Not authorized to complete this appointment.')
        if appt.status not in {Appointment.Status.CONFIRMED, Appointment.Status.PENDING}:
            return Response({'detail': 'Appointment cannot be marked completed from its current status.'}, status=status.HTTP_409_CONFLICT)

        appt.status = Appointment.Status.COMPLETED
        appt.save(update_fields=['status', 'updated_at'])
        log_audit_event(
            request=request,
            action='APPOINTMENT_COMPLETED',
            resource_type='Appointment',
            resource_id=str(appt.id),
            patient_uhid=appt.patient.uhid,
        )
        return Response(AppointmentSerializer(appt).data)

    @action(detail=True, methods=['post'], url_path='no-show')
    def no_show(self, request, pk=None):
        appt = self.get_object()
        user = request.user
        if not (
            user.is_receptionist
            or user.is_hospital_admin
            or user.is_super_admin
            or (user.is_doctor and appt.doctor.user_id == user.id)
        ):
            raise PermissionDenied('Not authorized to mark No Show.')
        if appt.status not in {Appointment.Status.CONFIRMED, Appointment.Status.PENDING}:
            return Response({'detail': 'Only Pending or Confirmed appointments can be marked No Show.'}, status=status.HTTP_409_CONFLICT)
        appt.status = Appointment.Status.NO_SHOW
        appt.save(update_fields=['status', 'updated_at'])
        log_audit_event(
            request=request,
            action='APPOINTMENT_NO_SHOW',
            resource_type='Appointment',
            resource_id=str(appt.id),
            patient_uhid=appt.patient.uhid,
        )
        return Response(AppointmentSerializer(appt).data)

    @action(detail=True, methods=['post'])
    def cancel(self, request, pk=None):
        appt = self.get_object()
        user = request.user
        if not (user.is_patient or user.is_receptionist or user.is_hospital_admin or user.is_super_admin):
            raise PermissionDenied('Not authorized to cancel this appointment.')

        if appt.status not in {Appointment.Status.PENDING, Appointment.Status.CONFIRMED}:
            return Response({'detail': 'Only Pending or Confirmed appointments can be cancelled.'}, status=status.HTTP_409_CONFLICT)

        # Enforce hospital cancellation policy for patient self-cancellations
        if user.is_patient:
            policy_hours = HospitalSettings.get_solo().appointment_cancel_hours
            appt_start = timezone.make_aware(
                datetime.combine(appt.appointment_date, appt.start_time),
                timezone.get_current_timezone(),
            )
            if appt_start - timezone.now() < timedelta(hours=policy_hours):
                return Response(
                    {
                        'detail': (
                            f'Hospital policy requires cancellations at least {policy_hours} hour(s) before '
                            f'the scheduled appointment. Please call reception for assistance.'
                        )
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

        serializer = AppointmentCancelSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        appt.status = Appointment.Status.CANCELLED
        appt.cancellation_reason = serializer.validated_data.get('cancellation_reason', '')
        appt.cancelled_by = user
        appt.save(update_fields=['status', 'cancellation_reason', 'cancelled_by', 'updated_at'])

        send_appointment_email(
            appt,
            EmailNotification.EventType.APPOINTMENT_CANCELLED,
            'Appointment Cancelled',
            'Your scheduled hospital appointment has been cancelled.',
            'Appointment Cancelled',
        )
        log_audit_event(
            request=request,
            action='APPOINTMENT_CANCELLED',
            resource_type='Appointment',
            resource_id=str(appt.id),
            patient_uhid=appt.patient.uhid,
            details={'reason': appt.cancellation_reason},
        )
        return Response(AppointmentSerializer(appt).data)

    @action(detail=True, methods=['post'])
    def reschedule(self, request, pk=None):
        appt = self.get_object()
        user = request.user
        if not (user.is_patient or user.is_receptionist or user.is_hospital_admin or user.is_super_admin):
            raise PermissionDenied('Not authorized to reschedule this appointment.')
        if appt.status not in {Appointment.Status.PENDING, Appointment.Status.CONFIRMED}:
            return Response({'detail': 'Only Pending or Confirmed appointments can be rescheduled.'}, status=status.HTTP_409_CONFLICT)

        if user.is_patient:
            policy_hours = HospitalSettings.get_solo().appointment_cancel_hours
            appt_start = timezone.make_aware(
                datetime.combine(appt.appointment_date, appt.start_time),
                timezone.get_current_timezone(),
            )
            if appt_start - timezone.now() < timedelta(hours=policy_hours):
                return Response(
                    {'detail': f'Rescheduling requires at least {policy_hours} hour(s) notice prior to appointment time.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        serializer = AppointmentRescheduleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        new_date = serializer.validated_data['appointment_date']
        new_start = serializer.validated_data['start_time']

        with transaction.atomic():
            new_end = _find_matching_available_slot(appt.doctor, new_date, new_start)
            appt.appointment_date = new_date
            appt.start_time = new_start
            appt.end_time = new_end
            appt.reminder_sent = False
            if serializer.validated_data.get('reason'):
                appt.notes = (appt.notes + f"\nRescheduled: {serializer.validated_data['reason']}").strip()
            appt.save()

        send_appointment_email(
            appt,
            EmailNotification.EventType.APPOINTMENT_RESCHEDULED,
            'Appointment Rescheduled',
            'Your hospital appointment has been rescheduled to a new date and time slot.',
            'Appointment Rescheduled',
        )
        log_audit_event(
            request=request,
            action='APPOINTMENT_RESCHEDULED',
            resource_type='Appointment',
            resource_id=str(appt.id),
            patient_uhid=appt.patient.uhid,
            details={'new_date': new_date.isoformat(), 'new_start': new_start.strftime('%H:%M')},
        )
        return Response(AppointmentSerializer(appt).data)

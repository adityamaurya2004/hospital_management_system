"""Serializers for administration, HR lifecycle governance, hospital settings, and audit logs."""

from django.apps import apps
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.utils import timezone
from rest_framework import serializers

from .models import AuditLog, HospitalSettings, HRReplacementHistory, validate_ten_digit_mobile
from .utils import validate_uploaded_file

User = get_user_model()


class UserManagementSerializer(serializers.ModelSerializer):
    """
    Serializer for Super Admin, HR employee management, and authorized Hospital Admin
    (Receptionist management) enforcing hierarchical role creation boundaries.
    """

    password = serializers.CharField(write_only=True, required=False, allow_blank=False)
    designation = serializers.CharField(write_only=True, required=False, allow_blank=True, default='')
    department = serializers.UUIDField(write_only=True, required=False, allow_null=True)
    shift = serializers.CharField(write_only=True, required=False, allow_blank=True, default='MORNING')
    joining_date = serializers.DateField(write_only=True, required=False, allow_null=True)
    staff_designation = serializers.SerializerMethodField()
    staff_department_name = serializers.SerializerMethodField()
    created_by_employee_id = serializers.SerializerMethodField()
    effective_role = serializers.ReadOnlyField()

    class Meta:
        model = User
        fields = [
            'id',
            'email',
            'employee_id',
            'salutation',
            'mobile_number',
            'full_name',
            'primary_role',
            'clinical_role',
            'effective_role',
            'can_manage_receptionists',
            'is_verified',
            'is_active',
            'last_login',
            'last_login_ip',
            'deactivated_at',
            'created_at',
            'updated_at',
            'password',
            'designation',
            'department',
            'shift',
            'joining_date',
            'staff_designation',
            'staff_department_name',
            'created_by_employee_id',
        ]
        read_only_fields = [
            'id',
            'employee_id',
            'effective_role',
            'last_login',
            'last_login_ip',
            'deactivated_at',
            'created_at',
            'updated_at',
            'staff_designation',
            'staff_department_name',
            'created_by_employee_id',
        ]

    def get_staff_designation(self, obj) -> str:
        sp = getattr(obj, 'staff_profile', None)
        if sp:
            return sp.designation
        dp = getattr(obj, 'doctor_profile', None)
        return dp.specialization if dp else ''

    def get_staff_department_name(self, obj) -> str:
        sp = getattr(obj, 'staff_profile', None)
        if sp and sp.department:
            return sp.department.name
        dp = getattr(obj, 'doctor_profile', None)
        return dp.department.name if dp and dp.department else ''

    def get_created_by_employee_id(self, obj) -> str:
        sp = getattr(obj, 'staff_profile', None)
        if sp and sp.created_by_employee_id:
            return sp.created_by_employee_id
        creator = getattr(obj, 'created_by', None)
        return (creator.employee_id or creator.email) if creator else ''

    def validate_email(self, value):
        return value.strip().lower()

    def validate_mobile_number(self, value):
        try:
            normalized = validate_ten_digit_mobile(value)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages)
        if not normalized:
            return None
        qs = User.objects.filter(mobile_number=normalized)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError('A user with this mobile number already exists.')
        return normalized

    def validate_password(self, value):
        validate_password(value)
        return value

    def validate(self, attrs):
        request = self.context['request']
        actor = request.user

        target_primary = attrs.get(
            'primary_role',
            self.instance.primary_role if self.instance else None,
        )
        target_clinical = attrs.get(
            'clinical_role',
            self.instance.clinical_role if self.instance else User.ClinicalRole.NONE,
        )

        if not actor.is_super_admin:
            if self.instance and self.instance.pk == actor.pk:
                raise serializers.ValidationError('You cannot modify your own role or account here.')

            if 'can_manage_receptionists' in attrs or 'is_verified' in attrs:
                raise serializers.ValidationError('Only Super Admin can change system permissions.')

            if actor.is_hr:
                allowed_clinical = {
                    User.ClinicalRole.NONE,
                    User.ClinicalRole.DOCTOR,
                    User.ClinicalRole.NURSE,
                    User.ClinicalRole.LAB_TECHNICIAN,
                    User.ClinicalRole.PHARMACIST,
                }
                if target_primary in {User.PrimaryRole.SUPER_ADMIN, User.PrimaryRole.HOSPITAL_ADMIN, User.PrimaryRole.PATIENT}:
                    raise serializers.ValidationError('HR cannot assign Super Admin, Hospital Admin, or Patient roles.')
                if target_clinical == User.ClinicalRole.HR:
                    raise serializers.ValidationError('Only Hospital Admin can appoint HR accounts.')
                if target_clinical not in allowed_clinical:
                    raise serializers.ValidationError('Invalid employee clinical designation.')
                if target_primary and target_primary != User.PrimaryRole.RECEPTIONIST:
                    raise serializers.ValidationError('HR can only create Receptionist or Clinical Employee accounts.')
                if self.instance is not None and (self.instance.is_admin_portal_user or self.instance.is_hr or self.instance.is_patient):
                    raise serializers.ValidationError('HR can only manage hospital employee accounts.')
            elif actor.is_hospital_admin and actor.can_manage_receptionists:
                if self.instance is None:
                    if target_primary not in {None, User.PrimaryRole.RECEPTIONIST}:
                        raise serializers.ValidationError('Hospital Admin can only create Receptionist accounts.')
                    if target_clinical != User.ClinicalRole.NONE:
                        raise serializers.ValidationError('Hospital Admin cannot assign clinical roles.')
                    attrs['primary_role'] = User.PrimaryRole.RECEPTIONIST
                    attrs['clinical_role'] = User.ClinicalRole.NONE
                else:
                    if self.instance.primary_role != User.PrimaryRole.RECEPTIONIST:
                        raise serializers.ValidationError('You can only update Receptionist accounts.')
                    if 'primary_role' in attrs and attrs['primary_role'] != self.instance.primary_role:
                        raise serializers.ValidationError('Only Super Admin can change primary system roles.')
                    if 'clinical_role' in attrs and attrs['clinical_role'] != self.instance.clinical_role:
                        raise serializers.ValidationError('Only Super Admin can change clinical roles.')
            else:
                raise serializers.ValidationError('Only Super Admin can manage system users and roles.')

        if self.instance and self.instance.pk == actor.pk:
            if 'primary_role' in attrs and attrs['primary_role'] != self.instance.primary_role:
                raise serializers.ValidationError('You cannot change your own primary role.')
            if attrs.get('is_active') is False:
                raise serializers.ValidationError('You cannot deactivate your own active Super Admin account.')

        if target_primary == User.PrimaryRole.PATIENT and target_clinical != User.ClinicalRole.NONE:
            raise serializers.ValidationError('A Patient account cannot have a clinical role.')

        if not target_primary and target_clinical == User.ClinicalRole.NONE:
            raise serializers.ValidationError('Assign either a primary role or a clinical role.')

        if self.instance is None and not attrs.get('password'):
            raise serializers.ValidationError({'password': 'Password is required when creating a user.'})

        return attrs

    def create(self, validated_data):
        password = validated_data.pop('password')
        designation = validated_data.pop('designation', '').strip()
        department_id = validated_data.pop('department', None)
        shift = validated_data.pop('shift', 'MORNING') or 'MORNING'
        joining_date = validated_data.pop('joining_date', None) or timezone.localdate()
        validated_data.setdefault('is_verified', True)
        actor = self.context['request'].user
        validated_data['created_by'] = actor
        validated_data['updated_by'] = actor

        try:
            with transaction.atomic():
                user = User.objects.create_user(password=password, **validated_data)
                category_map = {
                    'RECEPTIONIST': 'RECEPTIONIST',
                    'NURSE': 'NURSE',
                    'LAB_TECHNICIAN': 'LAB_TECHNICIAN',
                    'PHARMACIST': 'PHARMACIST',
                    'HR': 'HR',
                }
                staff_cat = category_map.get(user.effective_role)
                if staff_cat and (designation or department_id or actor.is_hr):
                    StaffProfile = apps.get_model('staff', 'StaffProfile')
                    Department = apps.get_model('departments', 'Department')
                    dept_obj = Department.objects.filter(pk=department_id).first() if department_id else None
                    StaffProfile.objects.get_or_create(
                        user=user,
                        defaults={
                            'staff_category': staff_cat,
                            'department': dept_obj,
                            'designation': designation or (user.get_clinical_role_display() if user.clinical_role != 'NONE' else 'Front Desk Coordinator'),
                            'shift': shift,
                            'joining_date': joining_date,
                            'created_by_employee_id': actor.employee_id or '',
                            'updated_by_employee_id': actor.employee_id or '',
                        },
                    )
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.message_dict if hasattr(exc, 'message_dict') else exc.messages)
        return user

    def update(self, instance, validated_data):
        password = validated_data.pop('password', None)
        designation = validated_data.pop('designation', None)
        department_id = validated_data.pop('department', None)
        shift = validated_data.pop('shift', None)
        validated_data.pop('joining_date', None)
        actor = self.context['request'].user
        validated_data['updated_by'] = actor

        for attr, val in validated_data.items():
            setattr(instance, attr, val)
        if password:
            instance.set_password(password)
        try:
            instance.full_clean()
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.message_dict if hasattr(exc, 'message_dict') else exc.messages)
        instance.save()

        staff_profile = getattr(instance, 'staff_profile', None)
        if staff_profile is not None:
            sp_fields = []
            if designation:
                staff_profile.designation = designation.strip()
                sp_fields.append('designation')
            if department_id:
                Department = apps.get_model('departments', 'Department')
                staff_profile.department = Department.objects.filter(pk=department_id).first()
                sp_fields.append('department')
            if shift:
                staff_profile.shift = shift
                sp_fields.append('shift')
            if 'is_active' in validated_data:
                staff_profile.is_active = instance.is_active
                sp_fields.append('is_active')
            if actor.employee_id:
                staff_profile.updated_by_employee_id = actor.employee_id
                sp_fields.append('updated_by_employee_id')
            if sp_fields:
                staff_profile.save(update_fields=sp_fields + ['updated_at'])
        return instance


class PublicHospitalConfigSerializer(serializers.ModelSerializer):
    """Public read-only hospital contact, branding, and policy information."""

    class Meta:
        model = HospitalSettings
        fields = [
            'hospital_name',
            'tagline',
            'established_year',
            'about_us',
            'logo',
            'email',
            'website',
            'address',
            'city',
            'state',
            'postal_code',
            'country',
            'whatsapp_number',
            'calling_number',
            'emergency_number',
            'currency_code',
            'currency_symbol',
            'appointment_cancel_hours',
        ]
        read_only_fields = fields


class HospitalSettingsSerializer(serializers.ModelSerializer):
    """Full Super-Admin-only hospital configuration serializer."""

    updated_by_email = serializers.CharField(source='updated_by.email', read_only=True)

    class Meta:
        model = HospitalSettings
        fields = [
            'id',
            'hospital_name',
            'tagline',
            'established_year',
            'about_us',
            'logo',
            'email',
            'website',
            'address',
            'city',
            'state',
            'postal_code',
            'country',
            'whatsapp_number',
            'calling_number',
            'emergency_number',
            'currency_code',
            'currency_symbol',
            'tax_rate_percent',
            'appointment_cancel_hours',
            'require_billing_clearance_for_discharge',
            'updated_by',
            'updated_by_email',
            'updated_at',
        ]
        read_only_fields = ['id', 'updated_by', 'updated_by_email', 'updated_at']

    def validate_logo(self, value):
        if value:
            try:
                validate_uploaded_file(value, settings.ALLOWED_LOGO_EXTENSIONS)
            except DjangoValidationError as exc:
                raise serializers.ValidationError(exc.messages)
        return value


class AuditLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = AuditLog
        fields = [
            'id',
            'actor',
            'actor_email',
            'actor_role',
            'action',
            'resource_type',
            'resource_id',
            'patient_uhid',
            'ip_address',
            'user_agent',
            'details',
            'created_at',
        ]
        read_only_fields = fields


class HRReplacementHistorySerializer(serializers.ModelSerializer):
    replaced_by_name = serializers.CharField(source='replaced_by.full_name', read_only=True)
    replaced_by_email = serializers.EmailField(source='replaced_by.email', read_only=True)

    class Meta:
        model = HRReplacementHistory
        fields = [
            'id',
            'previous_hr',
            'previous_hr_employee_id',
            'previous_hr_name',
            'previous_hr_designation',
            'last_working_date',
            'new_hr',
            'new_hr_employee_id',
            'new_hr_name',
            'appointment_date',
            'replaced_by',
            'replaced_by_name',
            'replaced_by_email',
            'reason',
            'created_at',
        ]
        read_only_fields = fields


class HRCreateAndReplaceSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    mobile_number = serializers.CharField(required=False, allow_blank=True, default='')
    salutation = serializers.CharField(max_length=15, required=False, allow_blank=True, default='')
    designation = serializers.CharField(max_length=120, required=False, default='HR Manager')
    department = serializers.UUIDField(required=False, allow_null=True)
    joining_date = serializers.DateField(required=False)
    password = serializers.CharField(write_only=True)
    replace_hr_id = serializers.UUIDField(required=False, allow_null=True)
    last_working_date = serializers.DateField(required=False, allow_null=True)
    replacement_reason = serializers.CharField(required=False, allow_blank=True, default='')

    def validate_email(self, value):
        clean = value.strip().lower()
        if User.objects.filter(email__iexact=clean).exists():
            raise serializers.ValidationError('A user with this email already exists.')
        return clean

    def validate_mobile_number(self, value):
        try:
            normalized = validate_ten_digit_mobile(value)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages)
        if normalized and User.objects.filter(mobile_number=normalized).exists():
            raise serializers.ValidationError('This mobile number is already registered.')
        return normalized

    def validate_password(self, value):
        validate_password(value)
        return value

    @transaction.atomic
    def create(self, validated_data):
        actor = self.context['request'].user
        StaffProfile = apps.get_model('staff', 'StaffProfile')
        Department = apps.get_model('departments', 'Department')

        replace_hr_id = validated_data.pop('replace_hr_id', None)
        last_working_date = validated_data.pop('last_working_date', None) or timezone.localdate()
        reason = validated_data.pop('replacement_reason', '').strip()
        designation = (validated_data.pop('designation', '') or 'HR Manager').strip()
        dept_id = validated_data.pop('department', None)
        joining_date = validated_data.pop('joining_date', None) or timezone.localdate()

        prev_hr = None
        if replace_hr_id:
            prev_hr = User.objects.filter(pk=replace_hr_id, clinical_role=User.ClinicalRole.HR).first()
            if not prev_hr:
                raise serializers.ValidationError({'replace_hr_id': 'Target previous HR account not found.'})

        new_hr = User.objects.create_user(
            email=validated_data['email'],
            password=validated_data['password'],
            full_name=validated_data['full_name'],
            mobile_number=validated_data.get('mobile_number'),
            salutation=validated_data.get('salutation', ''),
            primary_role=None,
            clinical_role=User.ClinicalRole.HR,
            is_verified=True,
            is_active=True,
            created_by=actor,
            updated_by=actor,
        )

        dept_obj = Department.objects.filter(pk=dept_id).first() if dept_id else None
        StaffProfile.objects.create(
            user=new_hr,
            staff_category='HR',
            department=dept_obj,
            designation=designation,
            joining_date=joining_date,
            is_active=True,
            created_by_employee_id=actor.employee_id or '',
            updated_by_employee_id=actor.employee_id or '',
        )

        prev_emp_id = ''
        prev_name = ''
        prev_desig = ''
        if prev_hr:
            prev_emp_id = prev_hr.employee_id or ''
            prev_name = prev_hr.full_name
            prev_sp = getattr(prev_hr, 'staff_profile', None)
            prev_desig = prev_sp.designation if prev_sp else 'HR Manager'
            prev_hr.is_active = False
            prev_hr.deactivated_by = actor
            prev_hr.updated_by = actor
            prev_hr.save(update_fields=['is_active', 'deactivated_at', 'deactivated_by', 'updated_by', 'updated_at'])
            if prev_sp:
                prev_sp.is_active = False
                prev_sp.leaving_date = last_working_date
                prev_sp.save(update_fields=['is_active', 'leaving_date', 'updated_at'])

        history = HRReplacementHistory.objects.create(
            previous_hr=prev_hr,
            previous_hr_employee_id=prev_emp_id,
            previous_hr_name=prev_name,
            previous_hr_designation=prev_desig,
            last_working_date=last_working_date if prev_hr else None,
            new_hr=new_hr,
            new_hr_employee_id=new_hr.employee_id,
            new_hr_name=new_hr.full_name,
            appointment_date=joining_date,
            replaced_by=actor,
            reason=reason or ('HR replacement handover' if prev_hr else 'Initial HR appointment'),
        )
        return new_hr, history


class ResetEmployeePasswordSerializer(serializers.Serializer):
    new_password = serializers.CharField(write_only=True)

    def validate_new_password(self, value):
        validate_password(value)
        return value

"""Idempotent development seed command creating initial hospital structure and role demo accounts."""

from datetime import date, time
from decimal import Decimal
from django.core.management.base import BaseCommand
from django.db import transaction

from accounts.models import CustomUser, HospitalSettings
from billing.models import HospitalExpense
from departments.models import Department
from doctors.models import DoctorProfile, DoctorSchedule
from laboratory.models import LaboratoryTest
from patients.models import PatientProfile
from pharmacy.models import Medicine
from staff.models import StaffProfile
from wards.models import Bed, Room, RoomCategory, Ward


class Command(BaseCommand):
    help = 'Seed multi-specialty departments, wards, beds, lab tests, medicines, and demo role accounts.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--if-empty',
            action='store_true',
            help='Only seed when no departments or doctor profiles exist yet.',
        )

    @transaction.atomic
    def handle(self, *args, **options):
        if options.get('if_empty') and (DoctorProfile.objects.exists() or Department.objects.exists()):
            self.stdout.write('Hospital departments/doctors already exist; skipping seed.')
            return

        hospital_settings = HospitalSettings.get_solo()
        if hospital_settings.whatsapp_number in ('', '[HOSPITAL_WHATSAPP_NUMBER]'):
            hospital_settings.whatsapp_number = '9999999999'
        if hospital_settings.calling_number in ('', '[HOSPITAL_CALLING_NUMBER]'):
            hospital_settings.calling_number = '+91 9999999999'
        hospital_settings.save(update_fields=['whatsapp_number', 'calling_number', 'updated_at'])

        # Users across roles
        super_admin, sa_created = CustomUser.objects.get_or_create(
            email='superadmin@hospital.local',
            defaults={
                'full_name': 'Dr. Vikramaditya Rao (Super Admin)',
                'mobile_number': '9900000001',
                'primary_role': CustomUser.PrimaryRole.SUPER_ADMIN,
                'clinical_role': CustomUser.ClinicalRole.NONE,
                'is_staff': True,
                'is_superuser': True,
                'is_verified': True,
            },
        )
        if sa_created or not super_admin.password or '$' not in super_admin.password:
            super_admin.set_password('HmsAdmin@123')
            super_admin.save()

        h_admin, created = CustomUser.objects.get_or_create(
            email='admin@hospital.local',
            defaults={
                'full_name': 'Nandini Deshmukh',
                'mobile_number': '9900000002',
                'primary_role': CustomUser.PrimaryRole.HOSPITAL_ADMIN,
                'can_manage_receptionists': True,
                'is_verified': True,
            },
        )
        if created:
            h_admin.set_password('HmsAdmin@123')
            h_admin.save()

        receptionist, created = CustomUser.objects.get_or_create(
            email='reception@hospital.local',
            defaults={
                'full_name': 'Pooja Kulkarni',
                'mobile_number': '9900000003',
                'primary_role': CustomUser.PrimaryRole.RECEPTIONIST,
                'is_verified': True,
            },
        )
        if created:
            receptionist.set_password('HmsStaff@123')
            receptionist.save()

        lab_tech, created = CustomUser.objects.get_or_create(
            email='labtech@hospital.local',
            defaults={
                'full_name': 'Ramesh Gowda',
                'mobile_number': '9900000004',
                'primary_role': None,
                'clinical_role': CustomUser.ClinicalRole.LAB_TECHNICIAN,
                'is_verified': True,
            },
        )
        if created:
            lab_tech.set_password('HmsStaff@123')
            lab_tech.save()

        pharmacist, created = CustomUser.objects.get_or_create(
            email='pharmacy@hospital.local',
            defaults={
                'full_name': 'Deepak Nair',
                'mobile_number': '9900000005',
                'primary_role': None,
                'clinical_role': CustomUser.ClinicalRole.PHARMACIST,
                'is_verified': True,
            },
        )
        if created:
            pharmacist.set_password('HmsStaff@123')
            pharmacist.save()

        nurse, created = CustomUser.objects.get_or_create(
            email='nurse@hospital.local',
            defaults={
                'full_name': 'Sneha Patel',
                'mobile_number': '9900000006',
                'primary_role': None,
                'clinical_role': CustomUser.ClinicalRole.NURSE,
                'is_verified': True,
            },
        )
        if not nurse.password or '$' not in nurse.password:
            nurse.set_password('HmsStaff@123')
            nurse.save()

        hr_user, hr_created = CustomUser.objects.get_or_create(
            email='hr@hospital.local',
            defaults={
                'full_name': 'Kavita Deshpande',
                'mobile_number': '9900000007',
                'salutation': "Ma'am",
                'primary_role': None,
                'clinical_role': CustomUser.ClinicalRole.HR,
                'is_verified': True,
                'created_by': h_admin,
                'updated_by': h_admin,
            },
        )
        if hr_created or not hr_user.password or '$' not in hr_user.password:
            hr_user.set_password('HmsStaff@123')
            hr_user.save()

        # Departments
        dept_specs = [
            ('Cardiology', 'CARD', '2nd Floor', '201'),
            ('General Medicine', 'GMED', '1st Floor', '101'),
            ('Orthopedics', 'ORTH', '3rd Floor', '301'),
            ('Dentistry & Oral Care', 'DENT', '1st Floor', '108'),
            ('Neurology', 'NEUR', '4th Floor', '401'),
            ('Pediatrics', 'PED', '1st Floor', '104'),
            ('Pathology & Diagnostics', 'PATH', 'Ground Floor', '008'),
        ]
        departments = {}
        for name, code, floor, ext in dept_specs:
            dept, _ = Department.objects.get_or_create(
                code=code,
                defaults={'name': name, 'floor': floor, 'phone_extension': ext},
            )
            departments[code] = dept

        # Staff Profiles
        StaffProfile.objects.get_or_create(
            user=h_admin,
            defaults={'staff_category': StaffProfile.Category.HOSPITAL_ADMIN, 'designation': 'Hospital Operations Manager'},
        )
        StaffProfile.objects.get_or_create(
            user=receptionist,
            defaults={'staff_category': StaffProfile.Category.RECEPTIONIST, 'department': departments['GMED'], 'designation': 'Front Desk Coordinator'},
        )
        StaffProfile.objects.get_or_create(
            user=lab_tech,
            defaults={'staff_category': StaffProfile.Category.LAB_TECHNICIAN, 'department': departments['PATH'], 'designation': 'Senior Diagnostic Technician'},
        )
        StaffProfile.objects.get_or_create(
            user=pharmacist,
            defaults={'staff_category': StaffProfile.Category.PHARMACIST, 'designation': 'Chief Clinical Pharmacist'},
        )
        StaffProfile.objects.get_or_create(
            user=nurse,
            defaults={'staff_category': StaffProfile.Category.NURSE, 'department': departments['CARD'], 'designation': 'Senior Staff Nurse'},
        )
        StaffProfile.objects.get_or_create(
            user=hr_user,
            defaults={'staff_category': StaffProfile.Category.HR, 'designation': 'Human Resources Manager'},
        )

        # Doctors & Schedules
        doc_specs = [
            ('dr.ananya@hospital.local', 'Ananya Iyer', '9900000011', 'CARD', 'Interventional Cardiology', 'MD, DM (Cardiology)', 'MCI-KAR-1011', 12, '900.00'),
            ('dr.rohan@hospital.local', 'Rohan Malhotra', '9900000012', 'GMED', 'Internal Medicine', 'MBBS, MD (General Medicine)', 'MCI-KAR-1012', 9, '600.00'),
            ('dr.meera@hospital.local', 'Meera Menon', '9900000013', 'ORTH', 'Orthopedic & Bone Surgery', 'MBBS, MS (Ortho)', 'MCI-KAR-1013', 11, '750.00'),
            ('dr.karthik@hospital.local', 'Karthik Bhat', '9900000014', 'PED', 'Pediatric & Neonatology', 'MBBS, MD (Pediatrics)', 'MCI-KAR-1014', 8, '650.00'),
            ('dr.neha@hospital.local', 'Neha Kulkarni', '9900000015', 'DENT', 'Dental & Maxillofacial Surgery (Dentist)', 'BDS, MDS', 'DCI-KAR-1015', 7, '500.00'),
            ('dr.siddharth@hospital.local', 'Siddharth Rao', '9900000016', 'NEUR', 'Neurology & Spine (Neurologist)', 'MD, DM (Neurology)', 'MCI-KAR-1016', 14, '1000.00'),
        ]
        for email, name, mobile, dept_code, spec, qual, reg, exp, fee in doc_specs:
            d_user, d_created = CustomUser.objects.get_or_create(
                email=email,
                defaults={
                    'full_name': name,
                    'mobile_number': mobile,
                    'primary_role': None,
                    'clinical_role': CustomUser.ClinicalRole.DOCTOR,
                    'is_verified': True,
                },
            )
            if d_created:
                d_user.set_password('HmsDoctor@123')
                d_user.save()

            doc_profile, _ = DoctorProfile.objects.get_or_create(
                user=d_user,
                defaults={
                    'department': departments[dept_code],
                    'specialization': spec,
                    'qualification': qual,
                    'registration_number': reg,
                    'experience_years': exp,
                    'consultation_fee': Decimal(fee),
                },
            )
            for day in range(6):  # Mon-Sat
                DoctorSchedule.objects.get_or_create(
                    doctor=doc_profile,
                    day_of_week=day,
                    start_time=time(9, 0),
                    defaults={'end_time': time(13, 0), 'slot_duration_minutes': 30, 'max_patients_per_slot': 2},
                )
                DoctorSchedule.objects.get_or_create(
                    doctor=doc_profile,
                    day_of_week=day,
                    start_time=time(16, 0),
                    defaults={'end_time': time(19, 0), 'slot_duration_minutes': 30, 'max_patients_per_slot': 2},
                )

        # Room Categories, Wards, Rooms, Beds
        cat_gen, _ = RoomCategory.objects.get_or_create(name='General Ward', defaults={'daily_room_charge': Decimal('1000.00'), 'daily_bed_charge': Decimal('400.00')})
        cat_pvt, _ = RoomCategory.objects.get_or_create(name='Private Suite', defaults={'daily_room_charge': Decimal('3000.00'), 'daily_bed_charge': Decimal('800.00')})
        cat_icu, _ = RoomCategory.objects.get_or_create(name='ICU', defaults={'daily_room_charge': Decimal('5500.00'), 'daily_bed_charge': Decimal('1500.00')})

        ward_gen, _ = Ward.objects.get_or_create(code='GENA', defaults={'name': 'General Ward A', 'department': departments['GMED'], 'floor': '1st Floor'})
        ward_card, _ = Ward.objects.get_or_create(code='ICUC', defaults={'name': 'Cardiac ICU', 'department': departments['CARD'], 'floor': '2nd Floor'})
        ward_orth, _ = Ward.objects.get_or_create(code='ORTP', defaults={'name': 'Ortho Private Wing', 'department': departments['ORTH'], 'floor': '3rd Floor'})

        rooms_spec = [
            (ward_gen, cat_gen, '101', '4-Bed General', ['B1', 'B2', 'B3', 'B4']),
            (ward_card, cat_icu, '201', 'ICU Critical Bay', ['B1', 'B2']),
            (ward_orth, cat_pvt, '301', 'Private Single', ['B1']),
            (ward_orth, cat_pvt, '302', 'Private Single', ['B1']),
        ]
        for ward, cat, r_num, r_type, beds in rooms_spec:
            room, _ = Room.objects.get_or_create(ward=ward, room_number=r_num, defaults={'category': cat, 'room_type': r_type})
            for b in beds:
                Bed.objects.get_or_create(room=room, bed_number=b)

        # Lab Tests
        lab_tests = [
            ('CBC01', 'Complete Blood Count (CBC)', 'Hematology', 'Whole Blood', '13.0 - 17.0', 'g/dL', '450.00'),
            ('LFT01', 'Liver Function Test (LFT)', 'Biochemistry', 'Serum', 'ALT < 45', 'U/L', '850.00'),
            ('LIP01', 'Lipid Profile', 'Cardiology', 'Fasting Serum', 'Total Chol < 200', 'mg/dL', '750.00'),
            ('ECG01', '12-Lead ECG', 'Cardiology', 'Diagnostic', 'Normal Sinus Rhythm', '', '400.00'),
        ]
        for code, name, cat_name, sample, norm, unit, price in lab_tests:
            LaboratoryTest.objects.get_or_create(
                test_code=code,
                defaults={'name': name, 'category': cat_name, 'sample_type': sample, 'normal_range': norm, 'unit': unit, 'price': Decimal(price)},
            )

        # Pharmacy Medicines
        meds = [
            ('PARA500', 'Paracetamol 500mg', 'Acetaminophen', 'Analgesic', 'Tablet', '4.00', 500),
            ('AMOX500', 'Amoxicillin 500mg', 'Amoxicillin', 'Antibiotic', 'Capsule', '12.00', 250),
            ('ATOR10', 'Atorvastatin 10mg', 'Atorvastatin', 'Cardiac', 'Tablet', '18.00', 300),
            ('PAN40', 'Pantoprazole 40mg', 'Pantoprazole', 'Gastro', 'Tablet', '9.50', 400),
        ]
        for code, name, gen, cat_name, unit, price, qty in meds:
            Medicine.objects.get_or_create(
                code=code,
                defaults={'name': name, 'generic_name': gen, 'category': cat_name, 'unit': unit, 'unit_price': Decimal(price), 'stock_quantity': qty},
            )

        # Demo Patient
        p_user, p_created = CustomUser.objects.get_or_create(
            email='patient@hospital.local',
            defaults={
                'full_name': 'Aarav Sharma',
                'mobile_number': '9900000099',
                'primary_role': CustomUser.PrimaryRole.PATIENT,
                'is_verified': True,
            },
        )
        if p_created:
            p_user.set_password('HmsPatient@123')
            p_user.save()
        PatientProfile.objects.get_or_create(
            user=p_user,
            defaults={
                'full_name': 'Aarav Sharma',
                'date_of_birth': date(1992, 8, 15),
                'gender': PatientProfile.Gender.MALE,
                'mobile_number': '9900000099',
                'email': 'patient@hospital.local',
                'address': '14 Indiranagar 100ft Road',
                'city': 'Bengaluru',
                'state': 'Karnataka',
                'postal_code': '560038',
                'emergency_contact_name': 'Priya Sharma',
                'emergency_contact_phone': '9900000098',
                'emergency_contact_relation': 'Spouse',
                'blood_group': PatientProfile.BloodGroup.B_POS,
                'registered_by': receptionist,
            },
        )

        # Initial operational expense sample for Super Admin analytics
        if not HospitalExpense.objects.exists():
            HospitalExpense.objects.create(
                category=HospitalExpense.Category.SUPPLIES,
                title='Initial Diagnostic & PPE Inventory',
                amount=Decimal('25000.00'),
                recorded_by=super_admin,
            )

        self.stdout.write(self.style.SUCCESS('Seeded multi-specialty HMS database successfully.'))

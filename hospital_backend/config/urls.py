"""Root URL configuration for Hospital Management System."""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/accounts/', include('accounts.urls')),
    path('api/departments/', include('departments.urls')),
    path('api/doctors/', include('doctors.urls')),
    path('api/staff/', include('staff.urls')),
    path('api/wards/', include('wards.urls')),
    path('api/patients/', include('patients.urls')),
    path('api/admissions/', include('admissions.urls')),
    path('api/notifications/', include('notifications.urls')),
    path('api/appointments/', include('appointments.urls')),
    path('api/medical-records/', include('medical_records.urls')),
    path('api/pharmacy/', include('pharmacy.urls')),
    path('api/laboratory/', include('laboratory.urls')),
    path('api/billing/', include('billing.urls')),
    path('api/dashboards/', include('dashboards.urls')),
    path('api/reports/', include('reports.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

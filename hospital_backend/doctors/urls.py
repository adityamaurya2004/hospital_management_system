from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import DoctorLeaveViewSet, DoctorProfileViewSet, DoctorScheduleViewSet, DoctorSelfProfileView

router = DefaultRouter()
router.register(r'schedules', DoctorScheduleViewSet, basename='doctor-schedules')
router.register(r'leaves', DoctorLeaveViewSet, basename='doctor-leaves')
router.register(r'', DoctorProfileViewSet, basename='doctors')

urlpatterns = [
    path('me/', DoctorSelfProfileView.as_view(), name='doctor-self-profile'),
    path('', include(router.urls)),
]

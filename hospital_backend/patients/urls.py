from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import PatientSelfProfileView, PatientSelfRegisterView, PatientViewSet

router = DefaultRouter()
router.register(r'', PatientViewSet, basename='patients')

urlpatterns = [
    path('self-register/', PatientSelfRegisterView.as_view(), name='patient-self-register'),
    path('me/', PatientSelfProfileView.as_view(), name='patient-self-profile'),
    path('', include(router.urls)),
]

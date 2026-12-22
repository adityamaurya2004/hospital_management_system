from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import LabReportViewSet, LabTestRequestViewSet, LaboratoryTestViewSet

router = DefaultRouter()
router.register(r'tests', LaboratoryTestViewSet, basename='lab-tests')
router.register(r'requests', LabTestRequestViewSet, basename='lab-requests')
router.register(r'reports', LabReportViewSet, basename='lab-reports')

urlpatterns = [
    path('', include(router.urls)),
]

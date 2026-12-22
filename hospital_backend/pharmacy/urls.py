from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import MedicineViewSet, PharmacyDispenseViewSet

router = DefaultRouter()
router.register(r'medicines', MedicineViewSet, basename='medicines')
router.register(r'dispenses', PharmacyDispenseViewSet, basename='pharmacy-dispenses')

urlpatterns = [
    path('', include(router.urls)),
]

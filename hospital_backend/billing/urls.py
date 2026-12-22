from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import HospitalExpenseViewSet, InvoiceViewSet, PaymentViewSet

router = DefaultRouter()
router.register(r'invoices', InvoiceViewSet, basename='invoices')
router.register(r'payments', PaymentViewSet, basename='payments')
router.register(r'expenses', HospitalExpenseViewSet, basename='expenses')

urlpatterns = [
    path('', include(router.urls)),
]

from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import StaffProfileViewSet

router = DefaultRouter()
router.register(r'', StaffProfileViewSet, basename='staff')

urlpatterns = [
    path('', include(router.urls)),
]

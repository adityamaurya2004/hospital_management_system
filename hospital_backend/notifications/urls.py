from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import EmailNotificationViewSet

router = DefaultRouter()
router.register(r'emails', EmailNotificationViewSet, basename='email-notifications')

urlpatterns = [
    path('', include(router.urls)),
]

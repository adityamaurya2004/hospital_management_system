from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import (
    BedViewSet,
    RoomCategoryViewSet,
    RoomViewSet,
    WardAvailabilitySummaryView,
    WardViewSet,
)

router = DefaultRouter()
router.register(r'categories', RoomCategoryViewSet, basename='room-categories')
router.register(r'rooms', RoomViewSet, basename='rooms')
router.register(r'beds', BedViewSet, basename='beds')
router.register(r'', WardViewSet, basename='wards')

urlpatterns = [
    path('availability-summary/', WardAvailabilitySummaryView.as_view(), name='wards-availability-summary'),
    path('', include(router.urls)),
]

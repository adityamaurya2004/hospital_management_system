from django.urls import path
from .views import OperationalReportExportView, OperationalReportView

urlpatterns = [
    path('operational/', OperationalReportView.as_view(), name='operational-report'),
    path('operational/export/', OperationalReportExportView.as_view(), name='operational-report-export'),
]

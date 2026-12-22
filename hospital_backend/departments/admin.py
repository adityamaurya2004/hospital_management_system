from django.contrib import admin
from .models import Department


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ('name', 'code', 'floor', 'is_active', 'created_at')
    search_fields = ('name', 'code')

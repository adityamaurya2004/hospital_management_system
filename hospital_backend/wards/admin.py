from django.contrib import admin
from .models import Bed, Room, RoomCategory, Ward


@admin.register(RoomCategory)
class RoomCategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'daily_room_charge', 'daily_bed_charge')


@admin.register(Ward)
class WardAdmin(admin.ModelAdmin):
    list_display = ('name', 'code', 'department', 'floor', 'gender_policy', 'is_active')


@admin.register(Room)
class RoomAdmin(admin.ModelAdmin):
    list_display = ('room_number', 'ward', 'category', 'room_type', 'status', 'is_active')


@admin.register(Bed)
class BedAdmin(admin.ModelAdmin):
    list_display = ('bed_identifier', 'room', 'bed_number', 'status', 'is_active')
    list_filter = ('status', 'is_active')

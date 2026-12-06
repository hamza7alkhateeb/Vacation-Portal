from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Team, User


@admin.register(User)
class PortalUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (("Portal", {"fields": ("role", "team")}),)
    add_fieldsets = UserAdmin.add_fieldsets + (("Portal", {"fields": ("role", "team")}),)
    list_display = ("username", "email", "first_name", "last_name", "role", "team", "is_staff")
    list_filter = UserAdmin.list_filter + ("role", "team")


@admin.register(Team)
class TeamAdmin(admin.ModelAdmin):
    list_display = ("name", "manager")
    search_fields = ("name",)

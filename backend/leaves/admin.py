from django.contrib import admin

from accounts.permissions import is_hr_admin

from .models import BalanceAdjustment, LeaveDeduction, LeaveRequest, LeaveRequestTransition, LeaveType, PublicHoliday


@admin.register(LeaveType)
class LeaveTypeAdmin(admin.ModelAdmin):
    """Read-only: BR-11 says leave types are added via migration (/add-leave-type)."""

    list_display = ("code", "name", "annual_allowance", "has_balance_limit", "allows_past_dates", "is_private")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(PublicHoliday)
class PublicHolidayAdmin(admin.ModelAdmin):
    list_display = ("date", "name")
    date_hierarchy = "date"

    def has_add_permission(self, request):
        # BR-80: only HR Admin can add public holidays.
        return is_hr_admin(request.user) and super().has_add_permission(request)

    def has_change_permission(self, request, obj=None):
        # BR-81: holidays are not changed after being set.
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(BalanceAdjustment)
class BalanceAdjustmentAdmin(admin.ModelAdmin):
    list_display = ("user", "leave_type", "year", "amount", "reason", "created_by", "created_at")
    list_filter = ("leave_type", "year")
    search_fields = ("user__username", "reason")
    fields = ("user", "leave_type", "year", "amount", "reason")

    def has_add_permission(self, request):
        # BR-54 / §2: only HR Admin adjusts balances.
        return is_hr_admin(request.user) and super().has_add_permission(request)

    def has_change_permission(self, request, obj=None):
        return False  # append-only log (BR-54)

    def has_delete_permission(self, request, obj=None):
        return False

    def save_model(self, request, obj, form, change):
        obj.created_by = request.user
        super().save_model(request, obj, form, change)


class LeaveRequestTransitionInline(admin.TabularInline):
    model = LeaveRequestTransition
    extra = 0
    can_delete = False
    readonly_fields = ("from_status", "to_status", "actor", "comment", "created_at")

    def has_add_permission(self, request, obj=None):
        return False


class LeaveDeductionInline(admin.TabularInline):
    model = LeaveDeduction
    extra = 0
    can_delete = False
    readonly_fields = ("year", "days")

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(LeaveRequest)
class LeaveRequestAdmin(admin.ModelAdmin):
    """Read-only: status changes must go through the state machine (BR-41) via the API."""

    list_display = ("id", "owner", "leave_type", "start_date", "end_date", "half_day", "days", "status")
    list_filter = ("status", "leave_type")
    search_fields = ("owner__username", "reason")
    date_hierarchy = "start_date"
    inlines = [LeaveRequestTransitionInline, LeaveDeductionInline]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

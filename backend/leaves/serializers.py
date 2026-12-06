from django.contrib.auth import get_user_model
from rest_framework import serializers

from accounts.permissions import is_hr_admin

from .models import BalanceAdjustment, LeaveRequest, LeaveRequestTransition, LeaveType, PublicHoliday
from .services import allowed_transitions

ACTION_FOR_STATUS = {
    LeaveRequest.Status.PENDING: "submit",
    LeaveRequest.Status.APPROVED: "approve",
    LeaveRequest.Status.REJECTED: "reject",
    LeaveRequest.Status.CANCELLED: "cancel",
}


class LeaveTypeSerializer(serializers.ModelSerializer):
    class Meta:
        model = LeaveType
        fields = ("id", "code", "name", "annual_allowance", "has_balance_limit", "allows_past_dates")
        read_only_fields = fields


class BalanceSerializer(serializers.Serializer):
    leave_type = LeaveTypeSerializer()
    year = serializers.IntegerField()
    allowance = serializers.DecimalField(max_digits=6, decimal_places=1)
    adjustments = serializers.DecimalField(max_digits=6, decimal_places=1)
    used = serializers.DecimalField(max_digits=6, decimal_places=1)
    remaining = serializers.DecimalField(max_digits=6, decimal_places=1)


class UserSummarySerializer(serializers.Serializer):
    id = serializers.IntegerField()
    username = serializers.CharField()
    first_name = serializers.CharField()
    last_name = serializers.CharField()


class TransitionSerializer(serializers.ModelSerializer):
    actor = UserSummarySerializer(allow_null=True)

    class Meta:
        model = LeaveRequestTransition
        fields = ("from_status", "to_status", "actor", "comment", "created_at")


class LeaveRequestSerializer(serializers.ModelSerializer):
    """Create/edit drafts (BR-42) and read requests. Full §8 validation runs on submit/approve."""

    # BR-61: must be an existing leave type.
    leave_type = serializers.PrimaryKeyRelatedField(queryset=LeaveType.objects.all())
    leave_type_code = serializers.CharField(source="leave_type.code", read_only=True)
    leave_type_name = serializers.CharField(source="leave_type.name", read_only=True)
    owner = UserSummarySerializer(read_only=True)
    transitions = TransitionSerializer(many=True, read_only=True)
    allowed_actions = serializers.SerializerMethodField()

    class Meta:
        model = LeaveRequest
        fields = (
            "id",
            "owner",
            "leave_type",
            "leave_type_code",
            "leave_type_name",
            "start_date",
            "end_date",
            "half_day",
            "reason",
            "status",
            "days",
            "created_at",
            "updated_at",
            "transitions",
            "allowed_actions",
        )
        read_only_fields = ("status", "days", "created_at", "updated_at")

    def validate(self, attrs):
        start = attrs.get("start_date", getattr(self.instance, "start_date", None))
        end = attrs.get("end_date", getattr(self.instance, "end_date", None))
        if start and end and start > end:
            raise serializers.ValidationError({"end_date": "Start date must be on or before end date (BR-60)."})
        return attrs

    def get_allowed_actions(self, obj):
        """UI hint only: which buttons to show. The server re-checks every action (BR-05)."""
        user = self.context["request"].user
        actions = [ACTION_FOR_STATUS[s] for s in allowed_transitions(obj, user)]
        if obj.status == LeaveRequest.Status.DRAFT and obj.owner_id == user.pk:
            actions += ["edit", "delete"]  # BR-42
        return actions


class CommentSerializer(serializers.Serializer):
    comment = serializers.CharField(required=False, allow_blank=True, default="")


class PublicHolidaySerializer(serializers.ModelSerializer):
    class Meta:
        model = PublicHoliday
        fields = ("id", "date", "name")


class BalanceAdjustmentSerializer(serializers.ModelSerializer):
    """HR balance adjustment (BR-54). Validation (reason, BR-55) runs in the model via adjust_balance()."""

    user = serializers.PrimaryKeyRelatedField(queryset=get_user_model().objects.filter(is_active=True))
    leave_type = serializers.PrimaryKeyRelatedField(queryset=LeaveType.objects.all())
    year = serializers.IntegerField(min_value=2000, max_value=2100)
    reason = serializers.CharField()  # BR-54: required (blank rejected)
    user_detail = UserSummarySerializer(source="user", read_only=True)
    leave_type_name = serializers.CharField(source="leave_type.name", read_only=True)
    created_by = UserSummarySerializer(read_only=True)

    class Meta:
        model = BalanceAdjustment
        fields = (
            "id",
            "user",
            "user_detail",
            "leave_type",
            "leave_type_name",
            "year",
            "amount",
            "reason",
            "created_by",
            "created_at",
        )
        read_only_fields = ("created_at",)


PRIVATE_LEAVE_CODE = "LEAVE"
PRIVATE_LEAVE_NAME = "Leave"


def can_see_private_type(viewer, owner):
    """BR-92: the employee, their team's Manager and HR Admins see a private leave type."""
    if viewer.pk == owner.pk or is_hr_admin(viewer):
        return True
    return owner.team_id is not None and owner.team.manager_id == viewer.pk


class CalendarEntrySerializer(serializers.ModelSerializer):
    """BR-92: who is off, when, and the leave type. The reason is deliberately NOT included.

    Private leave types (Sick) are masked as "Leave" for other employees. Needs
    context["request"] to know who is looking.
    """

    owner = UserSummarySerializer(read_only=True)
    team = serializers.CharField(source="owner.team.name", default=None, read_only=True)
    leave_type_code = serializers.SerializerMethodField()
    leave_type_name = serializers.SerializerMethodField()

    def _masked(self, obj):
        return obj.leave_type.is_private and not can_see_private_type(self.context["request"].user, obj.owner)

    def get_leave_type_code(self, obj):
        return PRIVATE_LEAVE_CODE if self._masked(obj) else obj.leave_type.code

    def get_leave_type_name(self, obj):
        return PRIVATE_LEAVE_NAME if self._masked(obj) else obj.leave_type.name

    class Meta:
        model = LeaveRequest
        fields = ("id", "owner", "team", "leave_type_code", "leave_type_name", "start_date", "end_date", "half_day")
        read_only_fields = fields

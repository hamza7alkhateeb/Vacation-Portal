from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class LeaveType(models.Model):
    """§3. Leave types are data, seeded by migrations (BR-11: add new ones via /add-leave-type)."""

    code = models.CharField(max_length=30, unique=True)
    name = models.CharField(max_length=100)
    # None = no balance tracked at all (e.g. Unpaid).
    annual_allowance = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    # BR-64: requested days must not exceed the remaining balance.
    has_balance_limit = models.BooleanField(default=True)
    # BR-66: start date may be in the past (only Sick today).
    allows_past_dates = models.BooleanField(default=False)
    # BR-92: shown as "Leave" on the team calendar to anyone but the employee,
    # their team's Manager and HR Admins (only Sick today).
    is_private = models.BooleanField(default=False)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return self.name

    @property
    def has_balance(self):
        return self.annual_allowance is not None


class PublicHoliday(models.Model):
    """BR-22: excluded from working days. BR-80: HR Admin only. BR-81: not changed afterwards."""

    date = models.DateField(unique=True)  # BR-70: plain calendar date
    name = models.CharField(max_length=100)

    class Meta:
        ordering = ["date"]

    def __str__(self):
        return f"{self.date} {self.name}"


class BalanceAdjustment(models.Model):
    """BR-54: an HR adjustment (up or down) to one user × leave type × year balance (BR-10).

    Append-only log. Remaining balance is computed from allowance, these rows and
    approved requests (BR-50); it is never stored.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="balance_adjustments"
    )
    leave_type = models.ForeignKey(LeaveType, on_delete=models.PROTECT, related_name="+")
    year = models.PositiveSmallIntegerField()
    amount = models.DecimalField(max_digits=5, decimal_places=1, help_text="Positive adds days, negative removes them.")
    reason = models.TextField()  # BR-54: required
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user} {self.leave_type.code} {self.year}: {self.amount:+}"

    def clean(self):
        super().clean()
        if not (self.reason or "").strip():
            raise ValidationError({"reason": "A reason is required (BR-54)."})
        if self.amount == 0:
            raise ValidationError({"amount": "Amount must not be zero."})
        if not (self.leave_type_id and self.user_id and self.year and self.amount is not None):
            return  # field-level errors are reported separately
        if not self.leave_type.has_balance:
            raise ValidationError({"leave_type": f"{self.leave_type.name} leave has no balance to adjust."})
        if self.pk is None:
            from .services import remaining_balance  # avoid circular import

            remaining = remaining_balance(self.user, self.leave_type, self.year)
            if remaining + self.amount < 0:
                # BR-55: a balance can never go below zero.
                raise ValidationError(
                    {"amount": f"Balance cannot go below zero (remaining {remaining}) (BR-55)."}
                )


class LeaveRequest(models.Model):
    """A leave request. Status changes only through leaves.services.transition() (§6)."""

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        PENDING = "PENDING", "Pending"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"
        CANCELLED = "CANCELLED", "Cancelled"

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="leave_requests")
    leave_type = models.ForeignKey(LeaveType, on_delete=models.PROTECT, related_name="+")
    start_date = models.DateField()  # BR-70: plain calendar dates
    end_date = models.DateField()
    half_day = models.BooleanField(default=False)  # §5
    reason = models.TextField(blank=True)  # BR-62: optional
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    # Working days (BR-24). Set on submit and re-set on approval; null while a draft is invalid.
    days = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-start_date", "-id"]
        indexes = [models.Index(fields=["owner", "status", "start_date", "end_date"])]

    def __str__(self):
        return f"{self.owner} {self.leave_type.code} {self.start_date}→{self.end_date} [{self.status}]"


class LeaveRequestTransition(models.Model):
    """BR-44: every state change records who made it, when, and the comment."""

    request = models.ForeignKey(LeaveRequest, on_delete=models.CASCADE, related_name="transitions")
    from_status = models.CharField(max_length=20, choices=LeaveRequest.Status.choices)
    to_status = models.CharField(max_length=20, choices=LeaveRequest.Status.choices)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+")
    comment = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]


class LeaveDeduction(models.Model):
    """Days an approved request takes from each calendar year's balance (BR-51, BR-56).

    Written once on approval and never recalculated (BR-81). Only rows whose request
    is still Approved count, so cancelling restores the balance in full (BR-52).
    """

    request = models.ForeignKey(LeaveRequest, on_delete=models.CASCADE, related_name="deductions")
    year = models.PositiveSmallIntegerField()
    days = models.DecimalField(max_digits=5, decimal_places=1)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["request", "year"], name="unique_deduction_per_year")]

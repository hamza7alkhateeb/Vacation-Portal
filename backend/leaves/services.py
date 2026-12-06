"""Leave domain logic shared by models, views and (later) request validation."""

from collections import Counter
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Q, Sum
from django.utils import timezone

from accounts.models import User
from accounts.permissions import is_hr_admin

from .models import BalanceAdjustment, LeaveDeduction, LeaveRequest, LeaveRequestTransition, PublicHoliday

HALF_DAY = Decimal("0.5")
Status = LeaveRequest.Status


def today():
    """BR-45, BR-66, BR-70: "today" is a calendar date, never a datetime."""
    return timezone.localdate()


def weekend_days():
    """BR-21: weekend weekday numbers come from settings, never hard-coded."""
    return frozenset(settings.LEAVE_WEEKEND_DAYS)


def working_days_by_year(start, end, half_day=False):
    """Working days in [start, end] split per calendar year: {year: Decimal}.

    §4: weekends (BR-21) and public holidays (BR-22) are excluded; the range is
    inclusive (BR-24). §5: a half-day is a single working day and counts 0.5.
    BR-56/BR-64 use the per-year split for deduction and balance checks.
    """
    if start > end:
        raise ValidationError("Start date must be on or before end date (BR-60).", code="BR-60")
    if half_day and start != end:
        raise ValidationError("A half-day must start and end on the same date (BR-31).", code="BR-31")

    weekend = weekend_days()
    holidays = set(PublicHoliday.objects.filter(date__range=(start, end)).values_list("date", flat=True))

    per_year = Counter()
    day = start
    while day <= end:
        if day.weekday() not in weekend and day not in holidays:
            per_year[day.year] += 1
        day += timedelta(days=1)

    if not per_year:
        if half_day:
            raise ValidationError("A half-day cannot fall on a weekend or public holiday (BR-32).", code="BR-32")
        raise ValidationError("The selected dates contain no working days (BR-23).", code="BR-23")

    if half_day:
        return {start.year: HALF_DAY}  # BR-30
    return {year: Decimal(count) for year, count in sorted(per_year.items())}


def working_days(start, end, half_day=False):
    """BR-24: request length in working days."""
    return sum(working_days_by_year(start, end, half_day).values(), Decimal(0))


def approved_days(user, leave_type, year):
    """Days of approved leave counted against `year` (BR-51, BR-56).

    Deductions of requests that are no longer Approved (i.e. cancelled) don't count,
    which restores the balance in full (BR-52).
    """
    return LeaveDeduction.objects.filter(
        request__owner=user,
        request__leave_type=leave_type,
        request__status=Status.APPROVED,
        year=year,
    ).aggregate(total=Sum("days"))["total"] or Decimal(0)


def balance_breakdown(user, leave_type, year):
    """BR-50: remaining = annual allowance + HR adjustments − approved days.

    Returns None for leave types without a balance (Unpaid).
    """
    if not leave_type.has_balance:
        return None
    adjustments = BalanceAdjustment.objects.filter(user=user, leave_type=leave_type, year=year).aggregate(
        total=Sum("amount")
    )["total"] or Decimal(0)
    used = approved_days(user, leave_type, year)
    return {
        "allowance": leave_type.annual_allowance,
        "adjustments": adjustments,
        "used": used,
        "remaining": leave_type.annual_allowance + adjustments - used,
    }


def remaining_balance(user, leave_type, year):
    breakdown = balance_breakdown(user, leave_type, year)
    return None if breakdown is None else breakdown["remaining"]


@transaction.atomic
def adjust_balance(*, user, leave_type, year, amount, reason, actor):
    """BR-54: HR Admin adjusts a balance up or down, with a reason; it is logged.

    Validation (reason, BR-55 non-negative) lives in BalanceAdjustment.clean() so the
    admin and this service share it. Caller must check that `actor` is an HR Admin (BR-05).
    """
    adjustment = BalanceAdjustment(
        user=user, leave_type=leave_type, year=year, amount=amount, reason=reason, created_by=actor
    )
    adjustment.full_clean()
    adjustment.save()
    return adjustment


# --- Leave requests: validation (§8) -----------------------------------------

ACTIVE_STATUSES = (Status.PENDING, Status.APPROVED)  # BR-63


def validate_request(leave_request, *, check_past_dates=True):
    """§8 checks, shared by submit and approve. Returns the per-year working days.

    `check_past_dates` is True on submit only: BR-66 is not re-checked at approval,
    so a late approval doesn't penalise the employee.
    Raises ValidationError listing every failed rule (error codes are the BR IDs).
    """
    errors = []
    req = leave_request

    if req.leave_type_id is None:  # BR-61
        errors.append(ValidationError("Leave type must exist (BR-61).", code="BR-61"))
    # BR-62: reason is optional, so it is not checked.

    per_year = None
    try:
        per_year = working_days_by_year(req.start_date, req.end_date, req.half_day)  # BR-60, BR-23, §5
    except ValidationError as exc:
        errors.extend(exc.error_list)

    # BR-66: start date today or later, except leave types that allow past dates (Sick).
    # Submit only.
    if (
        check_past_dates
        and req.leave_type_id
        and not req.leave_type.allows_past_dates
        and req.start_date < today()
    ):
        errors.append(ValidationError("Start date cannot be in the past (BR-66).", code="BR-66"))

    if per_year is not None:
        # BR-63: no overlap with the owner's other Pending/Approved requests.
        # A half-day occupies the whole date (BR-33), so plain date-range overlap applies.
        overlapping = (
            LeaveRequest.objects.filter(
                owner_id=req.owner_id,
                status__in=ACTIVE_STATUSES,
                start_date__lte=req.end_date,
                end_date__gte=req.start_date,
            )
            .exclude(pk=req.pk)
            .exists()
        )
        if overlapping:
            errors.append(ValidationError("These dates overlap another active request (BR-63).", code="BR-63"))

        # BR-64: sufficient balance, checked per calendar year (BR-56). Unpaid is exempt.
        leave_type = req.leave_type
        if req.leave_type_id and leave_type.has_balance and leave_type.has_balance_limit:
            for year, days in per_year.items():
                remaining = remaining_balance(req.owner, leave_type, year)
                if days > remaining:
                    errors.append(
                        ValidationError(
                            f"Not enough {leave_type.name} balance for {year}: "
                            f"requested {days}, remaining {remaining} (BR-64).",
                            code="BR-64",
                        )
                    )

    if errors:
        raise ValidationError(errors)
    return per_year


def draft_days(leave_request):
    """Best-effort working days for a draft (shown in the UI); None if the dates are invalid."""
    try:
        return working_days(leave_request.start_date, leave_request.end_date, leave_request.half_day)
    except ValidationError:
        return None


# --- Leave requests: permissions (§2) ----------------------------------------


def can_decide(actor, leave_request):
    """Who may approve/reject (§2, §6)."""
    owner = leave_request.owner
    if actor.pk == owner.pk:
        return False  # BR-03: never your own request, whatever your role
    if is_hr_admin(actor):
        return True  # HR Admin: all requests
    if owner.role == User.Role.MANAGER:
        return False  # BR-04: a Manager's own requests go to an HR Admin
    # Manager of the owner's team only.
    return actor.role == User.Role.MANAGER and owner.team_id is not None and owner.team.manager_id == actor.pk


def team_requests(user):
    """§2 "View team requests": Manager → own team, HR Admin → all. Drafts stay private."""
    qs = LeaveRequest.objects.exclude(status=Status.DRAFT)
    if is_hr_admin(user):
        return qs
    if user.role == User.Role.MANAGER:
        return qs.filter(owner__team__manager=user)
    raise PermissionDenied("Only Managers and HR Admins can view team requests.")


def visible_requests(user):
    """Everything `user` may read: own requests plus team requests (§2)."""
    own = Q(owner=user)
    if is_hr_admin(user):
        return LeaveRequest.objects.filter(own | ~Q(status=Status.DRAFT))
    if user.role == User.Role.MANAGER:
        return LeaveRequest.objects.filter(own | (Q(owner__team__manager=user) & ~Q(status=Status.DRAFT)))
    return LeaveRequest.objects.filter(own)


# --- Leave requests: state machine (§6) --------------------------------------


class TransitionNotAllowed(Exception):
    """The requested status change is not allowed from the current state (BR-40, BR-41, BR-45)."""

    def __init__(self, message, code):
        super().__init__(message)
        self.code = code


OWNER = "owner"
APPROVER = "approver"

# BR-41: the only allowed transitions, and who may make them. Anything else is refused.
# Rejected and Cancelled have no outgoing transitions (BR-40).
TRANSITIONS = {
    (Status.DRAFT, Status.PENDING): OWNER,
    (Status.PENDING, Status.APPROVED): APPROVER,
    (Status.PENDING, Status.REJECTED): APPROVER,
    (Status.PENDING, Status.CANCELLED): OWNER,
    (Status.APPROVED, Status.CANCELLED): OWNER,
}


def _actor_allowed(role, actor, leave_request):
    if role == OWNER:
        return actor.pk == leave_request.owner_id
    return can_decide(actor, leave_request)


def _transition_problem(leave_request, to_status, actor):
    """Why `actor` can't move `leave_request` to `to_status` now, or None if they can.

    Returns ("forbidden" | "conflict", message, code).
    """
    key = (leave_request.status, to_status)
    if key not in TRANSITIONS:
        current = leave_request.get_status_display()
        if leave_request.status in (Status.REJECTED, Status.CANCELLED):
            return ("conflict", f"A {current} request is final and cannot be changed (BR-40).", "BR-40")
        return ("conflict", f"Cannot change a {current} request to {Status(to_status).label} (BR-41).", "BR-41")
    if not _actor_allowed(TRANSITIONS[key], actor, leave_request):
        return ("forbidden", "You are not allowed to make this change.", "BR-05")
    # BR-45: an Approved request can only be cancelled before its start date.
    if key == (Status.APPROVED, Status.CANCELLED) and not today() < leave_request.start_date:
        return ("conflict", "Approved leave can only be cancelled before its start date (BR-45).", "BR-45")
    return None


def allowed_transitions(leave_request, actor):
    """Target statuses `actor` may move this request to now. For the UI only; the server re-checks."""
    return [
        to_status
        for (from_status, to_status) in TRANSITIONS
        if from_status == leave_request.status and _transition_problem(leave_request, to_status, actor) is None
    ]


@transaction.atomic
def transition(leave_request, to_status, actor, comment=""):
    """Move a request through the §6 lifecycle.

    Raises PermissionDenied (wrong actor), TransitionNotAllowed (not in the table,
    BR-41/BR-45) or ValidationError (§8 checks, BR-43 rejection comment).
    On failure nothing changes, so a failed approval leaves the request Pending (BR-65).
    """
    # Lock and re-read so two concurrent approvals can't both pass.
    leave_request = LeaveRequest.objects.select_for_update().select_related("owner__team", "leave_type").get(
        pk=leave_request.pk
    )
    comment = (comment or "").strip()

    problem = _transition_problem(leave_request, to_status, actor)
    if problem:
        kind, message, code = problem
        if kind == "forbidden":
            raise PermissionDenied(message)
        raise TransitionNotAllowed(message, code)

    if to_status == Status.REJECTED and not comment:
        raise ValidationError({"comment": ValidationError("A rejection needs a comment (BR-43).", code="BR-43")})

    from_status = leave_request.status
    if to_status in (Status.PENDING, Status.APPROVED):
        # §8: same checks on submit and approve, except BR-66 which is submit-only.
        per_year = validate_request(leave_request, check_past_dates=to_status == Status.PENDING)
        leave_request.days = sum(per_year.values(), Decimal(0))
        if to_status == Status.APPROVED:
            # BR-51: deduct on approval, each day against the year it falls in (BR-56).
            LeaveDeduction.objects.bulk_create(
                LeaveDeduction(request=leave_request, year=year, days=days) for year, days in per_year.items()
            )
    # Cancelling an Approved request needs no write here: its deductions stop counting
    # once the status is no longer Approved (BR-52). Cancelling a Pending one never
    # deducted anything (BR-53).

    leave_request.status = to_status
    leave_request.save(update_fields=["status", "days", "updated_at"])
    LeaveRequestTransition.objects.create(  # BR-44
        request=leave_request, from_status=from_status, to_status=to_status, actor=actor, comment=comment
    )
    return leave_request

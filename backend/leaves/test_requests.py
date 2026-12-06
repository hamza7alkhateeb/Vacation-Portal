"""Leave requests: lifecycle (§6), validation (§8), balances (§7) and permissions (§2)."""

import itertools
from datetime import date
from decimal import Decimal

import pytest
from django.core.exceptions import PermissionDenied, ValidationError
from django.urls import reverse

from leaves.models import LeaveDeduction, LeaveRequest, PublicHoliday
from leaves.services import (
    TRANSITIONS,
    TransitionNotAllowed,
    adjust_balance,
    remaining_balance,
    transition,
)

S = LeaveRequest.Status

# Today is pinned to Sun 2026-11-01 (conftest). Weekend Fri+Sat.
WEEK_START, WEEK_END = date(2026, 11, 8), date(2026, 11, 12)  # Sun → Thu: 5 working days
TEN_START, TEN_END = date(2026, 11, 8), date(2026, 11, 19)  # 10 working days
LATER_START, LATER_END = date(2026, 11, 22), date(2026, 11, 26)  # 5 working days


def draft(owner, leave_type, start=WEEK_START, end=WEEK_END, half_day=False, reason="Family trip"):
    return LeaveRequest.objects.create(
        owner=owner, leave_type=leave_type, start_date=start, end_date=end, half_day=half_day, reason=reason
    )


def submitted(owner, leave_type, **kwargs):
    return transition(draft(owner, leave_type, **kwargs), S.PENDING, owner)


def approved(owner, leave_type, approver, **kwargs):
    return transition(submitted(owner, leave_type, **kwargs), S.APPROVED, approver)


def error_codes(exc_info):
    return [e.code for e in exc_info.value.error_list]


# --- §6 state machine -------------------------------------------------------

ALL_PAIRS = [(a, b) for a, b in itertools.product(S.values, S.values) if (a, b) not in TRANSITIONS]


@pytest.mark.parametrize("from_status,to_status", ALL_PAIRS)
def test_BR_41_transitions_outside_table_refused(employee, annual, hr, from_status, to_status):
    req = draft(employee, annual)
    LeaveRequest.objects.filter(pk=req.pk).update(status=from_status)
    req.refresh_from_db()

    with pytest.raises(TransitionNotAllowed):
        transition(req, to_status, hr if to_status in (S.APPROVED, S.REJECTED) else employee, comment="x")

    req.refresh_from_db()
    assert req.status == from_status
    assert not req.transitions.exists()


@pytest.mark.parametrize("final", [S.REJECTED, S.CANCELLED])
def test_BR_40_rejected_and_cancelled_are_final(employee, annual, hr, final):
    req = submitted(employee, annual)
    transition(req, final, hr if final == S.REJECTED else employee, comment="No")

    for target in S.values:
        with pytest.raises(TransitionNotAllowed) as exc:
            transition(req, target, hr, comment="x")
        assert exc.value.code == "BR-40"


def test_BR_44_every_transition_recorded(employee, annual, manager, set_today):
    req = approved(employee, annual, manager)
    transition(req, S.CANCELLED, employee, comment="Plans changed")

    log = list(req.transitions.values_list("from_status", "to_status", "actor__username", "comment"))
    assert log == [
        (S.DRAFT, S.PENDING, "emp", ""),
        (S.PENDING, S.APPROVED, "manager", ""),
        (S.APPROVED, S.CANCELLED, "emp", "Plans changed"),
    ]
    assert all(t.created_at for t in req.transitions.all())


def test_BR_43_rejection_requires_comment(employee, annual, manager):
    req = submitted(employee, annual)

    with pytest.raises(ValidationError) as exc:
        transition(req, S.REJECTED, manager, comment="   ")
    assert exc.value.error_dict["comment"][0].code == "BR-43"
    req.refresh_from_db()
    assert req.status == S.PENDING

    transition(req, S.REJECTED, manager, comment="Team is short-staffed")
    req.refresh_from_db()
    assert req.status == S.REJECTED


def test_BR_43_approval_comment_optional(employee, annual, manager):
    req = approved(employee, annual, manager)
    assert req.status == S.APPROVED


def test_only_owner_can_submit_or_cancel(employee, other_employee, annual, manager, hr):
    req = draft(employee, annual)
    for actor in (other_employee, manager, hr):
        with pytest.raises(PermissionDenied):
            transition(req, S.PENDING, actor)

    transition(req, S.PENDING, employee)
    for actor in (other_employee, manager, hr):
        with pytest.raises(PermissionDenied):
            transition(req, S.CANCELLED, actor)


# --- §1/§2 who may approve --------------------------------------------------


def test_manager_can_approve_own_team(employee, annual, manager):
    assert approved(employee, annual, manager).status == S.APPROVED


def test_manager_cannot_approve_other_team(outsider, annual, manager):
    req = submitted(outsider, annual)

    with pytest.raises(PermissionDenied):
        transition(req, S.APPROVED, manager)


def test_employee_cannot_approve(employee, other_employee, annual):
    req = submitted(employee, annual)

    with pytest.raises(PermissionDenied):
        transition(req, S.APPROVED, other_employee)


def test_hr_admin_can_approve_any(outsider, annual, hr):
    assert approved(outsider, annual, hr).status == S.APPROVED


@pytest.mark.parametrize("decision", [S.APPROVED, S.REJECTED])
def test_BR_03_hr_admin_cannot_decide_own_request(hr, hr2, annual, decision):
    req = submitted(hr, annual)

    with pytest.raises(PermissionDenied):
        transition(req, decision, hr, comment="x")
    assert transition(req, decision, hr2, comment="x").status == decision


def test_BR_04_manager_request_goes_to_hr(manager, other_manager, annual, hr):
    req = submitted(manager, annual)

    for actor in (manager, other_manager):
        with pytest.raises(PermissionDenied):
            transition(req, S.APPROVED, actor)
    assert transition(req, S.APPROVED, hr).status == S.APPROVED


# --- §7 balances ------------------------------------------------------------


def test_BR_51_deducted_on_approval_not_submission(employee, annual, manager):
    req = submitted(employee, annual)
    assert remaining_balance(employee, annual, 2026) == Decimal(14)

    transition(req, S.APPROVED, manager)
    assert remaining_balance(employee, annual, 2026) == Decimal(9)


def test_BR_52_cancelling_approved_restores_in_full(employee, annual, manager):
    req = approved(employee, annual, manager)

    transition(req, S.CANCELLED, employee)

    assert remaining_balance(employee, annual, 2026) == Decimal(14)


def test_BR_53_cancelling_pending_does_not_change_balance(employee, annual):
    req = submitted(employee, annual)

    transition(req, S.CANCELLED, employee)

    assert remaining_balance(employee, annual, 2026) == Decimal(14)


def test_BR_56_cross_year_request_deducts_and_restores_per_year(employee, annual, manager):
    # Wed 2026-12-30, Thu 31 | Fri, Sat weekend | Sun 2027-01-03
    req = approved(employee, annual, manager, start=date(2026, 12, 30), end=date(2027, 1, 3))

    assert dict(req.deductions.values_list("year", "days")) == {2026: Decimal(2), 2027: Decimal(1)}
    assert remaining_balance(employee, annual, 2026) == Decimal(12)
    assert remaining_balance(employee, annual, 2027) == Decimal(13)

    transition(req, S.CANCELLED, employee)
    assert remaining_balance(employee, annual, 2026) == Decimal(14)
    assert remaining_balance(employee, annual, 2027) == Decimal(14)


def test_BR_30_half_day_deducts_half(employee, annual, manager):
    approved(employee, annual, manager, start=WEEK_START, end=WEEK_START, half_day=True)

    assert remaining_balance(employee, annual, 2026) == Decimal("13.5")


def test_BR_81_holiday_added_later_does_not_recalculate_approved(employee, annual, manager):
    approved(employee, annual, manager)
    PublicHoliday.objects.create(date=date(2026, 11, 10), name="New holiday")

    assert remaining_balance(employee, annual, 2026) == Decimal(9)


# --- BR-45 cancelling approved leave ----------------------------------------


@pytest.mark.parametrize(
    "today,allowed",
    [(date(2026, 11, 7), True), (WEEK_START, False), (date(2026, 11, 20), False)],
)
def test_BR_45_approved_cancel_only_before_start(employee, annual, manager, set_today, today, allowed):
    req = approved(employee, annual, manager)
    set_today(today)

    if allowed:
        assert transition(req, S.CANCELLED, employee).status == S.CANCELLED
    else:
        with pytest.raises(TransitionNotAllowed) as exc:
            transition(req, S.CANCELLED, employee)
        assert exc.value.code == "BR-45"
        req.refresh_from_db()
        assert req.status == S.APPROVED


def test_BR_45_pending_can_be_cancelled_any_time(employee, sick, set_today):
    req = submitted(employee, sick)
    set_today(date(2027, 1, 1))

    assert transition(req, S.CANCELLED, employee).status == S.CANCELLED


# --- §8 validation ----------------------------------------------------------


@pytest.mark.parametrize("reason", ["", "   "])
def test_BR_62_reason_optional(employee, annual, manager, reason):
    req = submitted(employee, annual, reason=reason)
    assert req.status == S.PENDING
    assert transition(req, S.APPROVED, manager).status == S.APPROVED


def test_BR_23_weekend_only_request_rejected(employee, annual):
    with pytest.raises(ValidationError) as exc:
        submitted(employee, annual, start=date(2026, 11, 13), end=date(2026, 11, 14))
    assert error_codes(exc) == ["BR-23"]


def test_BR_31_half_day_must_be_single_day(employee, annual):
    with pytest.raises(ValidationError) as exc:
        submitted(employee, annual, half_day=True)
    assert error_codes(exc) == ["BR-31"]


def test_BR_66_past_dates_rejected_for_annual(employee, annual):
    with pytest.raises(ValidationError) as exc:
        submitted(employee, annual, start=date(2026, 10, 25), end=date(2026, 10, 29))
    assert error_codes(exc) == ["BR-66"]


def test_BR_66_start_today_allowed(employee, annual):
    assert submitted(employee, annual, start=date(2026, 11, 1), end=date(2026, 11, 1)).status == S.PENDING


def test_BR_66_past_dates_allowed_for_sick(employee, sick):
    assert submitted(employee, sick, start=date(2026, 10, 25), end=date(2026, 10, 29)).status == S.PENDING


@pytest.mark.parametrize("other_status,blocks", [
    (S.PENDING, True),
    (S.APPROVED, True),
    (S.DRAFT, False),
    (S.REJECTED, False),
    (S.CANCELLED, False),
])
def test_BR_63_overlap_only_with_active_requests(employee, unpaid, other_status, blocks):
    other = draft(employee, unpaid, start=date(2026, 11, 10), end=date(2026, 11, 17))
    LeaveRequest.objects.filter(pk=other.pk).update(status=other_status)

    if blocks:
        with pytest.raises(ValidationError) as exc:
            submitted(employee, unpaid)
        assert error_codes(exc) == ["BR-63"]
    else:
        assert submitted(employee, unpaid).status == S.PENDING


def test_BR_63_other_users_requests_do_not_overlap(employee, other_employee, unpaid):
    submitted(other_employee, unpaid)

    assert submitted(employee, unpaid).status == S.PENDING


def test_BR_33_half_day_occupies_whole_date(employee, annual, unpaid):
    submitted(employee, annual, start=WEEK_START, end=WEEK_START, half_day=True)

    with pytest.raises(ValidationError) as exc:
        submitted(employee, unpaid, start=WEEK_START, end=WEEK_START, half_day=True)
    assert error_codes(exc) == ["BR-63"]


def test_BR_64_insufficient_balance_rejected(employee, annual, hr):
    adjust_balance(user=employee, leave_type=annual, year=2026, amount=Decimal(-10), reason="Used", actor=hr)

    with pytest.raises(ValidationError) as exc:
        submitted(employee, annual)  # 5 days, 4 remaining
    assert error_codes(exc) == ["BR-64"]


def test_BR_64_unpaid_has_no_limit(employee, unpaid):
    req = submitted(employee, unpaid, start=date(2026, 11, 8), end=date(2026, 12, 31))

    assert req.days > 14


def test_BR_64_balance_checked_per_year(employee, annual, hr):
    adjust_balance(user=employee, leave_type=annual, year=2026, amount=Decimal(-13), reason="Used", actor=hr)

    # 2 days in 2026 (only 1 left), 1 day in 2027 (14 left)
    with pytest.raises(ValidationError) as exc:
        submitted(employee, annual, start=date(2026, 12, 30), end=date(2027, 1, 3))
    assert error_codes(exc) == ["BR-64"]
    assert "2026" in exc.value.messages[0]


def test_validation_reports_all_failures(employee, annual):
    with pytest.raises(ValidationError) as exc:
        submitted(employee, annual, start=date(2026, 10, 25), end=date(2026, 10, 29), half_day=True)
    assert sorted(error_codes(exc)) == ["BR-31", "BR-66"]


def test_BR_65_approval_revalidates_balance_and_leaves_submitted(employee, annual, manager):
    first = submitted(employee, annual, start=TEN_START, end=TEN_END)  # 10 days
    second = submitted(employee, annual, start=LATER_START, end=LATER_END)  # 5 days; 14 left at submit
    transition(first, S.APPROVED, manager)  # 4 left

    with pytest.raises(ValidationError) as exc:
        transition(second, S.APPROVED, manager)
    assert error_codes(exc) == ["BR-64"]

    second.refresh_from_db()
    assert second.status == S.PENDING
    assert second.transitions.count() == 1  # only Draft → Pending
    assert not LeaveDeduction.objects.filter(request=second).exists()
    assert remaining_balance(employee, annual, 2026) == Decimal(4)


def test_BR_66_late_approval_allowed_after_start_date(employee, annual, manager, set_today):
    req = submitted(employee, annual)
    set_today(date(2026, 11, 9))  # leave started yesterday

    assert transition(req, S.APPROVED, manager).status == S.APPROVED
    assert remaining_balance(employee, annual, 2026) == Decimal(9)


def test_BR_66_past_dates_still_checked_on_submit(employee, annual, set_today):
    req = draft(employee, annual)
    set_today(date(2026, 11, 9))

    with pytest.raises(ValidationError) as exc:
        transition(req, S.PENDING, employee)
    assert error_codes(exc) == ["BR-66"]


# --- API --------------------------------------------------------------------

URL = "leave-request"


def list_url():
    return reverse(f"{URL}-list")


def detail_url(req, action=None):
    return reverse(f"{URL}-{action}" if action else f"{URL}-detail", args=[req.pk])


def payload(leave_type, **overrides):
    return {
        "leave_type": leave_type.pk,
        "start_date": "2026-11-08",
        "end_date": "2026-11-12",
        "half_day": False,
        "reason": "Family trip",
        **overrides,
    }


def test_BR_05_requests_require_authentication(api, db):
    assert api.get(list_url()).status_code == 403
    assert api.post(list_url(), {}, format="json").status_code == 403


def test_api_full_flow(api, employee, manager, annual):
    api.force_authenticate(employee)
    res = api.post(list_url(), payload(annual), format="json")
    assert res.status_code == 201
    assert res.data["status"] == S.DRAFT
    assert res.data["days"] == "5.0"
    assert res.data["owner"]["username"] == "emp"
    assert set(res.data["allowed_actions"]) == {"submit", "edit", "delete"}
    req = LeaveRequest.objects.get(pk=res.data["id"])

    res = api.post(detail_url(req, "submit"), format="json")
    assert res.status_code == 200
    assert res.data["status"] == S.PENDING
    assert res.data["allowed_actions"] == ["cancel"]

    api.force_authenticate(manager)
    res = api.get(detail_url(req))
    assert set(res.data["allowed_actions"]) == {"approve", "reject"}
    res = api.post(detail_url(req, "approve"), {"comment": "Enjoy"}, format="json")
    assert res.status_code == 200
    assert res.data["status"] == S.APPROVED
    assert res.data["transitions"][-1]["comment"] == "Enjoy"
    assert res.data["transitions"][-1]["actor"]["username"] == "manager"

    api.force_authenticate(employee)
    balances = {b["leave_type"]["code"]: b for b in api.get(reverse("my-balances"), {"year": 2026}).data}
    assert balances["ANNUAL"]["used"] == "5.0"
    assert balances["ANNUAL"]["remaining"] == "9.0"


def test_api_create_rejects_unknown_leave_type_BR_61(api, employee, annual):
    api.force_authenticate(employee)

    res = api.post(list_url(), {**payload(annual), "leave_type": 9999}, format="json")

    assert res.status_code == 400
    assert "leave_type" in res.data


def test_api_create_rejects_start_after_end_BR_60(api, employee, annual):
    api.force_authenticate(employee)

    res = api.post(list_url(), payload(annual, start_date="2026-11-12", end_date="2026-11-08"), format="json")

    assert res.status_code == 400


def test_api_owner_is_always_the_caller(api, employee, other_employee, annual):
    api.force_authenticate(employee)

    res = api.post(list_url(), {**payload(annual), "owner": other_employee.pk, "status": "APPROVED"}, format="json")

    assert res.status_code == 201
    req = LeaveRequest.objects.get(pk=res.data["id"])
    assert (req.owner, req.status) == (employee, S.DRAFT)


def test_api_validation_errors_carry_rule_codes(api, employee, annual):
    req = draft(employee, annual, start=date(2026, 11, 13), end=date(2026, 11, 14))  # Fri–Sat: weekend only
    api.force_authenticate(employee)

    res = api.post(detail_url(req, "submit"), format="json")

    assert res.status_code == 400
    assert res.data["non_field_errors"][0]["code"] == "BR-23"


def test_api_reject_without_comment_is_400(api, employee, manager, annual):
    req = submitted(employee, annual)
    api.force_authenticate(manager)

    res = api.post(detail_url(req, "reject"), {"comment": ""}, format="json")

    assert res.status_code == 400
    assert res.data["comment"][0]["code"] == "BR-43"


def test_api_invalid_transition_is_409(api, employee, manager, annual):
    req = approved(employee, annual, manager)
    api.force_authenticate(manager)

    res = api.post(detail_url(req, "approve"), format="json")

    assert res.status_code == 409


def test_api_cannot_approve_own_request(api, manager, annual):
    req = submitted(manager, annual)
    api.force_authenticate(manager)

    assert api.post(detail_url(req, "approve"), format="json").status_code == 403


@pytest.mark.parametrize("method", ["patch", "delete"])
def test_BR_42_only_drafts_can_be_edited_or_deleted(api, employee, annual, method):
    req = submitted(employee, annual)
    api.force_authenticate(employee)

    res = getattr(api, method)(detail_url(req), {"reason": "new"}, format="json")

    assert res.status_code == 409
    req.refresh_from_db()
    assert req.reason == "Family trip"


def test_BR_42_draft_can_be_edited_and_deleted(api, employee, annual):
    req = draft(employee, annual)
    api.force_authenticate(employee)

    res = api.patch(detail_url(req), {"end_date": "2026-11-08"}, format="json")
    assert res.status_code == 200
    assert res.data["days"] == "1.0"

    assert api.delete(detail_url(req)).status_code == 204
    assert not LeaveRequest.objects.filter(pk=req.pk).exists()


def test_other_employees_requests_are_hidden(api, employee, other_employee, annual):
    req = submitted(other_employee, annual)
    api.force_authenticate(employee)

    assert api.get(detail_url(req)).status_code == 404
    assert api.post(detail_url(req, "cancel"), format="json").status_code == 404
    assert api.get(list_url()).data["results"] == []


def test_team_scope_manager_sees_own_team_without_drafts(api, employee, manager, outsider, annual):
    mine = submitted(employee, annual)
    draft(employee, annual, start=LATER_START, end=LATER_END)
    submitted(outsider, annual)
    api.force_authenticate(manager)

    res = api.get(list_url(), {"scope": "team"})

    assert [r["id"] for r in res.data["results"]] == [mine.pk]


def test_team_scope_status_filter(api, employee, other_employee, manager, annual):
    pending = submitted(employee, annual)
    approved(other_employee, annual, manager)
    api.force_authenticate(manager)

    res = api.get(list_url(), {"scope": "team", "status": "PENDING"})

    assert [r["id"] for r in res.data["results"]] == [pending.pk]


def test_team_scope_hr_sees_all(api, employee, outsider, hr, annual):
    submitted(employee, annual)
    submitted(outsider, annual)
    api.force_authenticate(hr)

    assert api.get(list_url(), {"scope": "team"}).data["count"] == 2


def test_team_scope_forbidden_for_employees(api, employee):
    api.force_authenticate(employee)

    assert api.get(list_url(), {"scope": "team"}).status_code == 403


def test_manager_cannot_see_other_team_request(api, outsider, manager, annual):
    req = submitted(outsider, annual)
    api.force_authenticate(manager)

    assert api.get(detail_url(req)).status_code == 404
    assert api.post(detail_url(req, "approve"), format="json").status_code == 404


# --- pagination -------------------------------------------------------------


def _make_drafts(owner, leave_type, n):
    LeaveRequest.objects.bulk_create(
        LeaveRequest(owner=owner, leave_type=leave_type, start_date=WEEK_START, end_date=WEEK_END, reason="x")
        for _ in range(n)
    )


def test_request_list_is_paginated(api, employee, unpaid):
    _make_drafts(employee, unpaid, 25)
    api.force_authenticate(employee)

    first = api.get(list_url()).data
    assert first["count"] == 25
    assert len(first["results"]) == 20  # default page size
    assert first["previous"] is None
    assert first["next"] is not None

    second = api.get(list_url(), {"page": 2}).data
    assert len(second["results"]) == 5
    assert second["next"] is None
    assert {r["id"] for r in first["results"]}.isdisjoint(r["id"] for r in second["results"])


def test_request_list_page_size_param_is_capped(api, employee, unpaid):
    _make_drafts(employee, unpaid, 5)
    api.force_authenticate(employee)

    assert len(api.get(list_url(), {"page_size": 2}).data["results"]) == 2
    assert len(api.get(list_url(), {"page_size": 1000}).data["results"]) == 5  # capped at 100


def test_request_list_page_out_of_range_is_404(api, employee, unpaid):
    _make_drafts(employee, unpaid, 1)
    api.force_authenticate(employee)

    assert api.get(list_url(), {"page": 2}).status_code == 404


# --- migration 0004: Submitted → Pending ------------------------------------


def test_migration_0004_renames_submitted_rows_to_pending(employee, annual):
    import importlib

    from django.apps import apps

    migration = importlib.import_module("leaves.migrations.0004_rename_submitted_to_pending")
    req = draft(employee, annual)
    LeaveRequest.objects.filter(pk=req.pk).update(status="SUBMITTED")
    req.transitions.create(from_status="DRAFT", to_status="SUBMITTED", actor=employee)

    migration.rename("SUBMITTED", "PENDING")(apps, None)

    req.refresh_from_db()
    assert req.status == S.PENDING
    assert list(req.transitions.values_list("from_status", "to_status")) == [(S.DRAFT, S.PENDING)]

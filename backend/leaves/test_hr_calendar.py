"""Step 4: public holidays (§10), HR balance adjustments (§7), team calendar (§11)."""

from datetime import date
from decimal import Decimal

import pytest
from django.urls import reverse

from leaves.conftest import make_user
from leaves.models import BalanceAdjustment, LeaveRequest, PublicHoliday
from leaves.services import transition

S = LeaveRequest.Status


def make_request(owner, leave_type, start, end, status=S.APPROVED, reason="Private reason"):
    req = LeaveRequest.objects.create(
        owner=owner, leave_type=leave_type, start_date=start, end_date=end, reason=reason
    )
    LeaveRequest.objects.filter(pk=req.pk).update(status=status)
    req.refresh_from_db()
    return req


# --- §10 public holidays ----------------------------------------------------

HOLIDAYS = reverse("holiday-list")


def test_BR_05_holidays_require_authentication(api, db):
    assert api.get(HOLIDAYS).status_code == 403


def test_holidays_readable_by_everyone(api, employee):
    PublicHoliday.objects.create(date=date(2026, 12, 25), name="Christmas")
    PublicHoliday.objects.create(date=date(2027, 1, 1), name="New Year")
    api.force_authenticate(employee)

    res = api.get(HOLIDAYS, {"year": 2026})

    assert res.status_code == 200
    assert [(h["date"], h["name"]) for h in res.data["results"]] == [("2026-12-25", "Christmas")]


def test_BR_80_hr_admin_can_add_holiday(api, hr):
    api.force_authenticate(hr)

    res = api.post(HOLIDAYS, {"date": "2026-12-25", "name": "Christmas"}, format="json")

    assert res.status_code == 201
    assert PublicHoliday.objects.filter(date=date(2026, 12, 25), name="Christmas").exists()


@pytest.mark.parametrize("who", ["employee", "manager"])
def test_BR_80_only_hr_admin_can_add_holiday(api, request, who):
    api.force_authenticate(request.getfixturevalue(who))

    res = api.post(HOLIDAYS, {"date": "2026-12-25", "name": "Christmas"}, format="json")

    assert res.status_code == 403
    assert not PublicHoliday.objects.exists()


@pytest.mark.parametrize("method", ["put", "patch", "delete"])
def test_BR_81_holidays_cannot_be_changed(api, hr, method):
    holiday = PublicHoliday.objects.create(date=date(2026, 12, 25), name="Christmas")
    api.force_authenticate(hr)

    res = getattr(api, method)(reverse("holiday-detail", args=[holiday.pk]), {"name": "X"}, format="json")

    assert res.status_code == 405
    holiday.refresh_from_db()
    assert holiday.name == "Christmas"


def test_duplicate_holiday_date_rejected(api, hr):
    PublicHoliday.objects.create(date=date(2026, 12, 25), name="Christmas")
    api.force_authenticate(hr)

    res = api.post(HOLIDAYS, {"date": "2026-12-25", "name": "Again"}, format="json")

    assert res.status_code == 400
    assert "date" in res.data


def test_holiday_name_required(api, hr):
    api.force_authenticate(hr)

    assert api.post(HOLIDAYS, {"date": "2026-12-25", "name": ""}, format="json").status_code == 400


# --- §7 HR balance adjustments ----------------------------------------------

ADJUSTMENTS = reverse("adjustment-list")


def adjustment(user, leave_type, amount="2", reason="Overtime compensation", year=2026):
    return {"user": user.pk, "leave_type": leave_type.pk, "year": year, "amount": amount, "reason": reason}


def test_BR_54_hr_admin_adjusts_balance(api, hr, employee, annual):
    api.force_authenticate(hr)

    res = api.post(ADJUSTMENTS, adjustment(employee, annual, amount="2.5"), format="json")

    assert res.status_code == 201
    assert res.data["created_by"]["username"] == "hr"
    assert res.data["user_detail"]["username"] == "emp"
    adj = BalanceAdjustment.objects.get()
    assert (adj.amount, adj.created_by) == (Decimal("2.5"), hr)

    balances = api.get(reverse("my-balances"), {"user": employee.pk, "year": 2026}).data
    annual_row = next(b for b in balances if b["leave_type"]["code"] == "ANNUAL")
    assert annual_row["remaining"] == "16.5"


@pytest.mark.parametrize("who", ["employee", "manager"])
def test_only_hr_admin_can_adjust_or_list(api, request, who, employee, annual):
    api.force_authenticate(request.getfixturevalue(who))

    assert api.post(ADJUSTMENTS, adjustment(employee, annual), format="json").status_code == 403
    assert api.get(ADJUSTMENTS).status_code == 403
    assert not BalanceAdjustment.objects.exists()


def test_BR_54_reason_required(api, hr, employee, annual):
    api.force_authenticate(hr)

    res = api.post(ADJUSTMENTS, adjustment(employee, annual, reason=""), format="json")

    assert res.status_code == 400
    assert "reason" in res.data


def test_BR_55_adjustment_below_zero_rejected(api, hr, employee, annual):
    api.force_authenticate(hr)

    res = api.post(ADJUSTMENTS, adjustment(employee, annual, amount="-14.5"), format="json")

    assert res.status_code == 400
    assert "amount" in res.data
    assert not BalanceAdjustment.objects.exists()


def test_unpaid_cannot_be_adjusted(api, hr, employee, unpaid):
    api.force_authenticate(hr)

    res = api.post(ADJUSTMENTS, adjustment(employee, unpaid), format="json")

    assert res.status_code == 400
    assert "leave_type" in res.data


def test_adjustment_log_filters(api, hr, employee, other_employee, annual, sick):
    api.force_authenticate(hr)
    api.post(ADJUSTMENTS, adjustment(employee, annual), format="json")
    api.post(ADJUSTMENTS, adjustment(employee, sick, year=2027), format="json")
    api.post(ADJUSTMENTS, adjustment(other_employee, annual), format="json")

    res = api.get(ADJUSTMENTS, {"user": employee.pk, "year": 2026})

    assert res.data["count"] == 1
    assert res.data["results"][0]["leave_type_name"] == "Annual"


@pytest.mark.parametrize("method", ["put", "patch", "delete"])
def test_BR_54_adjustments_are_append_only(api, hr, employee, annual, method):
    api.force_authenticate(hr)
    adj_id = api.post(ADJUSTMENTS, adjustment(employee, annual), format="json").data["id"]

    res = getattr(api, method)(f"{ADJUSTMENTS}{adj_id}/", {"amount": "5"}, format="json")

    assert res.status_code in (404, 405)  # no detail route at all
    assert BalanceAdjustment.objects.get().amount == Decimal(2)


def test_employee_cannot_view_other_users_balance(api, employee, other_employee):
    api.force_authenticate(employee)

    assert api.get(reverse("my-balances"), {"user": other_employee.pk}).status_code == 403
    assert api.get(reverse("my-balances"), {"user": employee.pk}).status_code == 200


def test_hr_balance_view_unknown_user_is_404(api, hr):
    api.force_authenticate(hr)

    assert api.get(reverse("my-balances"), {"user": 99999}).status_code == 404


# --- §11 team calendar ------------------------------------------------------

CALENDAR = reverse("team-calendar")
NOV = {"start": "2026-11-01", "end": "2026-11-30"}


def owners(res):
    return sorted(e["owner"]["username"] for e in res.data["entries"])


def test_BR_90_calendar_shows_approved_only(api, employee, other_employee, annual):
    make_request(other_employee, annual, date(2026, 11, 8), date(2026, 11, 10), status=S.APPROVED)
    for status in (S.DRAFT, S.PENDING, S.REJECTED, S.CANCELLED):
        make_request(employee, annual, date(2026, 11, 15), date(2026, 11, 16), status=status)
    api.force_authenticate(employee)

    res = api.get(CALENDAR, NOV)

    assert res.status_code == 200
    assert owners(res) == ["other"]


def test_BR_91_employee_sees_own_team_only(api, employee, other_employee, outsider, annual):
    make_request(other_employee, annual, date(2026, 11, 8), date(2026, 11, 10))
    make_request(outsider, annual, date(2026, 11, 8), date(2026, 11, 10))
    api.force_authenticate(employee)

    assert owners(api.get(CALENDAR, NOV)) == ["other"]


def test_BR_91_manager_sees_own_team_only(api, manager, employee, outsider, annual):
    make_request(employee, annual, date(2026, 11, 8), date(2026, 11, 10))
    make_request(outsider, annual, date(2026, 11, 8), date(2026, 11, 10))
    api.force_authenticate(manager)

    assert owners(api.get(CALENDAR, NOV)) == ["emp"]


def test_BR_91_team_param_cannot_widen_scope(api, employee, outsider, other_team, annual):
    make_request(outsider, annual, date(2026, 11, 8), date(2026, 11, 10))
    api.force_authenticate(employee)

    assert owners(api.get(CALENDAR, {**NOV, "team": other_team.pk})) == []


def test_BR_91_hr_admin_sees_everyone_and_can_filter(api, hr, employee, outsider, other_team, annual):
    make_request(employee, annual, date(2026, 11, 8), date(2026, 11, 10))
    make_request(outsider, annual, date(2026, 11, 8), date(2026, 11, 10))
    api.force_authenticate(hr)

    assert owners(api.get(CALENDAR, NOV)) == ["emp", "sales_emp"]
    assert owners(api.get(CALENDAR, {**NOV, "team": other_team.pk})) == ["sales_emp"]


def test_BR_92_calendar_shows_leave_type_but_hides_reason(api, employee, other_employee, annual):
    make_request(other_employee, annual, date(2026, 11, 8), date(2026, 11, 10), reason="Family wedding")
    api.force_authenticate(employee)

    res = api.get(CALENDAR, NOV)

    entry = res.data["entries"][0]
    assert set(entry) == {
        "id", "owner", "team", "leave_type_code", "leave_type_name", "start_date", "end_date", "half_day",
    }
    assert (entry["leave_type_code"], entry["leave_type_name"]) == ("ANNUAL", "Annual")
    assert "Family wedding" not in res.content.decode()


def test_BR_92_sick_is_private_type(sick, annual, unpaid):
    assert (sick.is_private, annual.is_private, unpaid.is_private) == (True, False, False)


def test_BR_92_sick_shown_as_leave_to_colleagues(api, employee, other_employee, sick):
    make_request(other_employee, sick, date(2026, 11, 8), date(2026, 11, 10), reason="Medical appointment")
    api.force_authenticate(employee)

    res = api.get(CALENDAR, NOV)

    entry = res.data["entries"][0]
    assert (entry["leave_type_code"], entry["leave_type_name"]) == ("LEAVE", "Leave")
    body = res.content.decode()
    assert "Sick" not in body and "SICK" not in body and "Medical appointment" not in body


@pytest.mark.parametrize("viewer", ["employee", "manager", "hr"])
def test_BR_92_sick_visible_to_owner_manager_and_hr(api, request, employee, manager, sick, viewer):
    make_request(employee, sick, date(2026, 11, 8), date(2026, 11, 10))
    api.force_authenticate(request.getfixturevalue(viewer))

    entry = api.get(CALENDAR, NOV).data["entries"][0]

    assert (entry["leave_type_code"], entry["leave_type_name"]) == ("SICK", "Sick")


def test_BR_92_sick_masked_for_manager_of_other_team(outsider, other_manager, manager):
    # Only HR can see across teams, so check the masking rule directly for a foreign manager.
    from leaves.serializers import can_see_private_type

    assert can_see_private_type(other_manager, outsider) is True  # their own team
    assert can_see_private_type(manager, outsider) is False  # someone else's team


def test_calendar_includes_requests_overlapping_range_edges(api, employee, other_employee, annual):
    make_request(other_employee, annual, date(2026, 10, 28), date(2026, 11, 2))  # starts before
    make_request(employee, annual, date(2026, 11, 29), date(2026, 12, 3))  # ends after
    make_request(employee, annual, date(2026, 12, 6), date(2026, 12, 7))  # outside
    api.force_authenticate(employee)

    assert owners(api.get(CALENDAR, NOV)) == ["emp", "other"]


def test_calendar_returns_holidays_and_weekend_config(api, employee, settings):
    settings.LEAVE_WEEKEND_DAYS = [4, 5]
    PublicHoliday.objects.create(date=date(2026, 11, 10), name="Holiday")
    PublicHoliday.objects.create(date=date(2026, 12, 10), name="Outside")
    api.force_authenticate(employee)

    res = api.get(CALENDAR, NOV)

    assert res.data["weekend_days"] == [4, 5]  # BR-21
    assert [h["name"] for h in res.data["holidays"]] == ["Holiday"]


def test_non_hr_user_without_team_sees_no_entries(api, employee, annual):
    loner = make_user("loner", role="MANAGER")  # invalid per BR-02, but must not leak data
    make_request(employee, annual, date(2026, 11, 8), date(2026, 11, 10))
    api.force_authenticate(loner)

    assert owners(api.get(CALENDAR, NOV)) == []


@pytest.mark.parametrize(
    "params",
    [
        {},
        {"start": "2026-11-01"},
        {"start": "2026-11-30", "end": "2026-11-01"},
        {"start": "bad", "end": "2026-11-30"},
        {"start": "2026-01-01", "end": "2026-12-31"},  # > 92 days
    ],
)
def test_calendar_rejects_bad_ranges(api, employee, params):
    api.force_authenticate(employee)

    assert api.get(CALENDAR, params).status_code == 400


def test_BR_05_calendar_requires_authentication(api, db):
    assert api.get(CALENDAR, NOV).status_code == 403


def test_approved_via_state_machine_appears_on_calendar(api, employee, other_employee, manager, annual):
    req = LeaveRequest.objects.create(
        owner=employee, leave_type=annual, start_date=date(2026, 11, 8), end_date=date(2026, 11, 9), reason="Trip"
    )
    transition(req, S.PENDING, employee)
    api.force_authenticate(other_employee)
    assert owners(api.get(CALENDAR, NOV)) == []

    transition(req, S.APPROVED, manager)
    assert owners(api.get(CALENDAR, NOV)) == ["emp"]

from datetime import date
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.urls import reverse

from leaves.models import BalanceAdjustment, LeaveType, PublicHoliday
from leaves.services import adjust_balance, remaining_balance, working_days, working_days_by_year

# Reference week (default weekend Fri+Sat, BR-21):
# Sun 2026-11-08 … Thu 2026-11-12, Fri 2026-11-13, Sat 2026-11-14, Sun 2026-11-15
SUN, TUE, THU, FRI, SAT, NEXT_SUN = (date(2026, 11, d) for d in (8, 10, 12, 13, 14, 15))


# --- §3 leave types ---------------------------------------------------------


def test_BR_11_seeded_leave_types(db):
    rows = {
        t.code: (t.annual_allowance, t.has_balance_limit, t.allows_past_dates)
        for t in LeaveType.objects.all()
    }
    assert rows == {
        "ANNUAL": (Decimal("14"), True, False),
        "SICK": (Decimal("14"), True, True),  # BR-66: Sick may use past dates
        "UNPAID": (None, False, False),
    }


# --- §4 working days --------------------------------------------------------


@pytest.mark.parametrize(
    "start,end,holidays,expected",
    [
        (SUN, THU, [], 5),  # Sun → Thu: 5 weekdays
        (THU, NEXT_SUN, [], 2),  # Thu → Sun: Thu, Fri, Sat, Sun
        (SUN, THU, [TUE], 4),  # Sun → Thu with a holiday on Tue
        (SUN, SUN, [], 1),  # single day, inclusive
    ],
)
def test_BR_24_working_days_examples(db, start, end, holidays, expected):
    for d in holidays:
        PublicHoliday.objects.create(date=d, name="Holiday")

    assert working_days(start, end) == Decimal(expected)


def test_BR_23_weekend_only_range_rejected(db):
    with pytest.raises(ValidationError) as exc:
        working_days(FRI, SAT)
    assert exc.value.code == "BR-23"


def test_BR_22_holiday_only_range_rejected(db):
    PublicHoliday.objects.create(date=TUE, name="Holiday")

    with pytest.raises(ValidationError) as exc:
        working_days(TUE, TUE)
    assert exc.value.code == "BR-23"


def test_BR_60_start_after_end_rejected(db):
    with pytest.raises(ValidationError) as exc:
        working_days(THU, SUN)
    assert exc.value.code == "BR-60"


def test_BR_21_weekend_comes_from_settings(db, settings):
    settings.LEAVE_WEEKEND_DAYS = [5, 6]  # Sat + Sun

    assert working_days(THU, NEXT_SUN) == Decimal(2)  # Thu, Fri
    assert working_days(FRI, FRI) == Decimal(1)


# --- §5 half days -----------------------------------------------------------


def test_BR_30_half_day_counts_half(db):
    assert working_days(SUN, SUN, half_day=True) == Decimal("0.5")


def test_BR_31_half_day_multi_day_rejected(db):
    with pytest.raises(ValidationError) as exc:
        working_days(SUN, TUE, half_day=True)
    assert exc.value.code == "BR-31"


def test_BR_32_half_day_on_weekend_rejected(db):
    with pytest.raises(ValidationError) as exc:
        working_days(FRI, FRI, half_day=True)
    assert exc.value.code == "BR-32"


def test_BR_32_half_day_on_holiday_rejected(db):
    PublicHoliday.objects.create(date=TUE, name="Holiday")

    with pytest.raises(ValidationError) as exc:
        working_days(TUE, TUE, half_day=True)
    assert exc.value.code == "BR-32"


# --- §9 two-year span -------------------------------------------------------


def test_BR_56_span_two_years_split_per_year(db):
    # Wed 2026-12-30, Thu 31 | Fri 2027-01-01, Sat 02 (weekend) | Sun 03
    assert working_days_by_year(date(2026, 12, 30), date(2027, 1, 3)) == {
        2026: Decimal(2),
        2027: Decimal(1),
    }


def test_BR_56_holiday_excluded_in_second_year(db):
    PublicHoliday.objects.create(date=date(2027, 1, 3), name="New Year (observed)")

    assert working_days_by_year(date(2026, 12, 30), date(2027, 1, 3)) == {2026: Decimal(2)}


# --- §7 balances ------------------------------------------------------------


def test_BR_50_remaining_balance_is_allowance_plus_adjustments(employee, hr, annual):
    assert remaining_balance(employee, annual, 2026) == Decimal(14)

    adjust_balance(user=employee, leave_type=annual, year=2026, amount=Decimal(3), reason="Bonus", actor=hr)
    adjust_balance(user=employee, leave_type=annual, year=2026, amount=Decimal("-1.5"), reason="Fix", actor=hr)

    assert remaining_balance(employee, annual, 2026) == Decimal("15.5")


def test_BR_10_balance_is_per_user_type_and_year(employee, other_employee, hr, annual):
    adjust_balance(user=employee, leave_type=annual, year=2026, amount=Decimal(2), reason="Bonus", actor=hr)

    assert remaining_balance(employee, annual, 2027) == Decimal(14)
    assert remaining_balance(other_employee, annual, 2026) == Decimal(14)
    assert remaining_balance(employee, LeaveType.objects.get(code="SICK"), 2026) == Decimal(14)


def test_unpaid_has_no_balance(employee, unpaid):
    assert remaining_balance(employee, unpaid, 2026) is None


def test_BR_54_adjustment_logs_actor(employee, hr, annual):
    adj = adjust_balance(user=employee, leave_type=annual, year=2026, amount=Decimal(1), reason="Bonus", actor=hr)

    assert adj.created_by == hr
    assert adj.created_at is not None


@pytest.mark.parametrize("reason", ["", "   "])
def test_BR_54_adjustment_requires_reason(employee, hr, annual, reason):
    with pytest.raises(ValidationError) as exc:
        adjust_balance(user=employee, leave_type=annual, year=2026, amount=Decimal(1), reason=reason, actor=hr)
    assert "reason" in exc.value.message_dict
    assert not BalanceAdjustment.objects.exists()


def test_BR_55_adjustment_below_zero_rejected(employee, hr, annual):
    adjust_balance(user=employee, leave_type=annual, year=2026, amount=Decimal(-14), reason="Zero out", actor=hr)

    with pytest.raises(ValidationError) as exc:
        adjust_balance(user=employee, leave_type=annual, year=2026, amount=Decimal("-0.5"), reason="More", actor=hr)
    assert "amount" in exc.value.message_dict
    assert remaining_balance(employee, annual, 2026) == Decimal(0)


def test_adjusting_unpaid_rejected(employee, hr, unpaid):
    with pytest.raises(ValidationError) as exc:
        adjust_balance(user=employee, leave_type=unpaid, year=2026, amount=Decimal(1), reason="x", actor=hr)
    assert "leave_type" in exc.value.message_dict


# --- API --------------------------------------------------------------------


def test_BR_05_leave_endpoints_require_authentication(api, db):
    assert api.get(reverse("leave-types")).status_code == 403
    assert api.get(reverse("my-balances")).status_code == 403


def test_leave_types_endpoint_lists_types(api, employee):
    api.force_authenticate(employee)

    res = api.get(reverse("leave-types"))

    assert res.status_code == 200
    assert [t["code"] for t in res.data] == ["ANNUAL", "SICK", "UNPAID"]


def test_balances_endpoint_returns_only_own_balances(api, employee, other_employee, hr, annual):
    adjust_balance(user=other_employee, leave_type=annual, year=2026, amount=Decimal(5), reason="x", actor=hr)
    adjust_balance(user=employee, leave_type=annual, year=2026, amount=Decimal(1), reason="x", actor=hr)
    api.force_authenticate(employee)

    res = api.get(reverse("my-balances"), {"year": 2026})

    assert res.status_code == 200
    by_code = {row["leave_type"]["code"]: row for row in res.data}
    assert set(by_code) == {"ANNUAL", "SICK"}  # Unpaid has no balance
    assert by_code["ANNUAL"] == {
        **by_code["ANNUAL"],
        "year": 2026,
        "allowance": "14.0",
        "adjustments": "1.0",
        "used": "0.0",
        "remaining": "15.0",
    }


def test_balances_endpoint_defaults_to_current_year(api, employee):
    api.force_authenticate(employee)

    res = api.get(reverse("my-balances"))

    assert res.status_code == 200
    assert {row["year"] for row in res.data} == {date.today().year}


@pytest.mark.parametrize("year", ["abc", "1999"])
def test_balances_endpoint_rejects_bad_year(api, employee, year):
    api.force_authenticate(employee)

    assert api.get(reverse("my-balances"), {"year": year}).status_code == 400

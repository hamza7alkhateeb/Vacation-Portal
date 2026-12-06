"""Shared fixtures for leaves tests.

Users: `manager` runs `team` (members: manager, employee, other_employee);
`other_manager` runs `other_team` (members: other_manager, outsider); `hr`, `hr2` have no team.
"Today" is pinned to Sun 2026-11-01 via leaves.services.today (use `set_today` to move it).
"""

from datetime import date

import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from accounts.models import Team
from leaves.models import LeaveType

TODAY = date(2026, 11, 1)  # a Sunday


def make_user(username, role="EMPLOYEE", team=None):
    return get_user_model().objects.create_user(username=username, password="x", role=role, team=team)


@pytest.fixture(autouse=True)
def set_today(monkeypatch):
    current = {"date": TODAY}
    monkeypatch.setattr("leaves.services.today", lambda: current["date"])

    def setter(d):
        current["date"] = d

    return setter


@pytest.fixture
def team(db):
    return Team.objects.create(name="Engineering")


@pytest.fixture
def manager(team):
    user = make_user("manager", role="MANAGER", team=team)
    team.manager = user
    team.save()
    return user


@pytest.fixture
def employee(team, manager):
    return make_user("emp", team=team)


@pytest.fixture
def other_employee(team, manager):
    return make_user("other", team=team)


@pytest.fixture
def other_team(db):
    return Team.objects.create(name="Sales")


@pytest.fixture
def other_manager(other_team):
    user = make_user("sales_manager", role="MANAGER", team=other_team)
    other_team.manager = user
    other_team.save()
    return user


@pytest.fixture
def outsider(other_team, other_manager):
    return make_user("sales_emp", team=other_team)


@pytest.fixture
def hr(db):
    return make_user("hr", role="HR_ADMIN")


@pytest.fixture
def hr2(db):
    return make_user("hr2", role="HR_ADMIN")


@pytest.fixture
def annual(db):
    return LeaveType.objects.get(code="ANNUAL")


@pytest.fixture
def sick(db):
    return LeaveType.objects.get(code="SICK")


@pytest.fixture
def unpaid(db):
    return LeaveType.objects.get(code="UNPAID")


@pytest.fixture
def api():
    return APIClient()

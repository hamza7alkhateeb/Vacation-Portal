import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.urls import reverse
from rest_framework.test import APIClient

from accounts.models import Team

PASSWORD = "S3cure-pass!"


@pytest.fixture
def user(db):
    return get_user_model().objects.create_user(
        username="alice", password=PASSWORD, first_name="Alice", role="MANAGER"
    )


@pytest.fixture
def client():
    return APIClient()


def test_login_success_returns_user_and_starts_session(client, user):
    res = client.post(reverse("auth-login"), {"username": "alice", "password": PASSWORD}, format="json")

    assert res.status_code == 200
    assert res.data["user"]["username"] == "alice"
    assert res.data["user"]["role"] == "MANAGER"
    assert "password" not in res.data["user"]
    assert res.data["csrfToken"]
    assert client.get(reverse("auth-me")).status_code == 200


@pytest.mark.parametrize(
    "username,password",
    [("alice", "wrong"), ("nobody", PASSWORD)],
)
def test_login_bad_credentials_rejected_with_generic_message(client, user, username, password):
    res = client.post(reverse("auth-login"), {"username": username, "password": password}, format="json")

    assert res.status_code == 400
    assert res.data["non_field_errors"] == ["Invalid username or password."]
    assert client.get(reverse("auth-me")).status_code == 403


def test_login_inactive_user_rejected(client, user):
    user.is_active = False
    user.save()

    res = client.post(reverse("auth-login"), {"username": "alice", "password": PASSWORD}, format="json")

    assert res.status_code == 400


def test_login_missing_fields_rejected(client, db):
    res = client.post(reverse("auth-login"), {}, format="json")

    assert res.status_code == 400
    assert set(res.data) == {"username", "password"}


def test_login_requires_csrf_token(user):
    client = APIClient(enforce_csrf_checks=True)
    url = reverse("auth-login")
    body = {"username": "alice", "password": PASSWORD}

    assert client.post(url, body, format="json").status_code == 403

    token = client.get(reverse("auth-csrf")).data["csrfToken"]
    assert client.post(url, body, format="json", HTTP_X_CSRFTOKEN=token).status_code == 200


def test_BR_05_me_requires_authentication(client, db):
    assert client.get(reverse("auth-me")).status_code == 403


def test_me_returns_current_user(client, user):
    client.force_authenticate(user)

    res = client.get(reverse("auth-me"))

    assert res.status_code == 200
    assert res.data == {
        "id": user.id,
        "username": "alice",
        "first_name": "Alice",
        "last_name": "",
        "email": "",
        "role": "MANAGER",
    }


def test_logout_ends_session(client, user):
    client.login(username="alice", password=PASSWORD)

    assert client.post(reverse("auth-logout")).status_code == 204
    assert client.get(reverse("auth-me")).status_code == 403


def test_logout_requires_authentication(client, db):
    assert client.post(reverse("auth-logout")).status_code == 403


# --- BR-02 teams ------------------------------------------------------------

@pytest.mark.parametrize("role", ["EMPLOYEE", "MANAGER"])
def test_BR_02_employee_and_manager_require_team(db, role):
    user = get_user_model()(username="bob", role=role)
    user.set_password(PASSWORD)

    with pytest.raises(ValidationError) as exc:
        user.full_clean()
    assert "team" in exc.value.message_dict


def test_BR_02_hr_admin_needs_no_team(db):
    user = get_user_model()(username="hr", role="HR_ADMIN")
    user.set_password(PASSWORD)

    user.full_clean()  # no error


def test_BR_02_team_manager_must_have_manager_role(db):
    team = Team.objects.create(name="Ops")
    employee = get_user_model().objects.create_user(username="emp", password=PASSWORD, team=team)
    team.manager = employee

    with pytest.raises(ValidationError) as exc:
        team.full_clean()
    assert "manager" in exc.value.message_dict

    employee.role = "MANAGER"
    employee.save()
    team.full_clean()  # no error


# --- HR user directory / teams ----------------------------------------------


@pytest.fixture
def hr_user(db):
    return get_user_model().objects.create_user(username="hr", password=PASSWORD, role="HR_ADMIN")


def test_user_directory_is_hr_only(client, user):
    client.force_authenticate(user)  # a Manager

    assert client.get(reverse("user-directory")).status_code == 403


def test_user_directory_search(client, hr_user, db):
    team = Team.objects.create(name="Ops")
    get_user_model().objects.create_user(username="omar", first_name="Omar", password=PASSWORD, team=team)
    get_user_model().objects.create_user(username="lina", first_name="Lina", password=PASSWORD, team=team)
    get_user_model().objects.create_user(username="gone", first_name="Omar", password=PASSWORD, is_active=False)
    client.force_authenticate(hr_user)

    res = client.get(reverse("user-directory"), {"search": "oma"})

    assert res.status_code == 200
    assert [u["username"] for u in res.data["results"]] == ["omar"]
    assert res.data["results"][0]["team"] == {"id": team.id, "name": "Ops"}


def test_team_list(client, user, db):
    Team.objects.create(name="Ops")
    client.force_authenticate(user)

    res = client.get(reverse("team-list"))

    assert res.status_code == 200
    assert [t["name"] for t in res.data] == ["Ops"]


def test_user_directory_lookup_by_id(client, hr_user, user):
    client.force_authenticate(hr_user)

    res = client.get(reverse("user-directory"), {"id": user.pk})

    assert [u["username"] for u in res.data["results"]] == ["alice"]
    assert client.get(reverse("user-directory"), {"id": "x"}).status_code == 400

from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.db import models


class Team(models.Model):
    """BR-02: each team has one Manager."""

    name = models.CharField(max_length=100, unique=True)
    # Nullable so a team can be created before its manager user exists
    # (the manager must belong to a team, BR-02).
    manager = models.ForeignKey(
        "accounts.User",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="managed_teams",
    )

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    def clean(self):
        super().clean()
        if self.manager_id and self.manager.role != User.Role.MANAGER:
            raise ValidationError({"manager": "The team manager must have the Manager role."})


class User(AbstractUser):
    """Portal user. Roles and their permissions: docs/leave-policy.md §1–2."""

    class Role(models.TextChoices):
        EMPLOYEE = "EMPLOYEE", "Employee"
        MANAGER = "MANAGER", "Manager"
        HR_ADMIN = "HR_ADMIN", "HR Admin"

    # BR-01: every user has exactly one role.
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.EMPLOYEE)
    # BR-02: every Employee and Manager belongs to one team. HR Admins may have none.
    team = models.ForeignKey(
        Team,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="members",
    )

    def clean(self):
        super().clean()
        if self.role in (self.Role.EMPLOYEE, self.Role.MANAGER) and self.team_id is None:
            raise ValidationError({"team": "Employees and Managers must belong to a team (BR-02)."})

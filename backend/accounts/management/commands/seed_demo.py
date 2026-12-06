"""Create demo teams and users for local testing. Safe to re-run.

    docker compose exec backend python manage.py seed_demo

Accounts are listed in demo.md at the repo root. Refuses to run when DEBUG is off.
"""

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts.models import Team

DEMO_PASSWORD = "Aya@123prod"

# team name → (manager, [employees]); each user: (username, first_name, last_name)
TEAMS = {
    "Engineering": (
        ("eng.manager", "Sara", "Haddad"),
        [("eng.emp1", "Omar", "Khalil"), ("eng.emp2", "Lina", "Nasser")],
    ),
    "Sales": (
        ("sales.manager", "Karim", "Saleh"),
        [("sales.emp1", "Maya", "Aziz")],
    ),
}
# A second HR Admin, so HR's own requests can be approved by another HR Admin (BR-03).
HR_ADMINS = [("hr.admin", "Rana", "Odeh")]


class Command(BaseCommand):
    help = "Create demo teams and users (DEBUG only). Re-running resets their passwords and roles."

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("seed_demo only runs with DEBUG=True.")

        User = get_user_model()

        def upsert(username, first, last, role, team=None):
            user, created = User.objects.update_or_create(
                username=username,
                defaults={"first_name": first, "last_name": last, "role": role, "team": team, "is_active": True},
            )
            user.set_password(DEMO_PASSWORD)
            user.save()
            self.stdout.write(f"  {'created' if created else 'updated'}  {username:<15} {role:<9} {team or '-'}")
            return user

        for team_name, (manager, employees) in TEAMS.items():
            team, _ = Team.objects.get_or_create(name=team_name)
            team.manager = upsert(*manager, role=User.Role.MANAGER, team=team)
            team.save()
            for employee in employees:
                upsert(*employee, role=User.Role.EMPLOYEE, team=team)

        for hr in HR_ADMINS:
            upsert(*hr, role=User.Role.HR_ADMIN)

        self.stdout.write(self.style.SUCCESS(f"Demo data ready. Password for all demo users: {DEMO_PASSWORD}"))

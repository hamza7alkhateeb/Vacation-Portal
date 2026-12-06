# BR-11: seed the MVP leave types (docs/leave-policy.md §3)

from decimal import Decimal

from django.db import migrations

LEAVE_TYPES = [
    # code, name, annual_allowance, has_balance_limit, allows_past_dates
    ("ANNUAL", "Annual", Decimal("14"), True, False),
    # BR-12: no medical note or attachment required. BR-66: past dates allowed.
    ("SICK", "Sick", Decimal("14"), True, True),
    # No balance, no limit.
    ("UNPAID", "Unpaid", None, False, False),
]


def seed(apps, schema_editor):
    LeaveType = apps.get_model("leaves", "LeaveType")
    for code, name, allowance, limit, past in LEAVE_TYPES:
        LeaveType.objects.update_or_create(
            code=code,
            defaults={
                "name": name,
                "annual_allowance": allowance,
                "has_balance_limit": limit,
                "allows_past_dates": past,
            },
        )


def unseed(apps, schema_editor):
    LeaveType = apps.get_model("leaves", "LeaveType")
    LeaveType.objects.filter(code__in=[row[0] for row in LEAVE_TYPES]).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('leaves', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(seed, unseed),
    ]

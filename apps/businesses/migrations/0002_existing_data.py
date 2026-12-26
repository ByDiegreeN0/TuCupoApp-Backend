"""
What existed before there were several businesses belongs to the first one, with the
hours it already had. A new installation starts without any.
"""

from django.db import migrations

CODE = "BARBERIA-CENTRAL"
OWNED = (
    ("accounts", "User"),
    ("services", "Service"),
    ("faq", "FaqItem"),
    ("appointments", "Appointment"),
)


def adopt(apps, schema_editor):
    models = [apps.get_model(*names) for names in OWNED]
    if not any(model.objects.exists() for model in models):
        return
    hours = apps.get_model("appointments", "BusinessHours").objects.get()
    business = apps.get_model("businesses", "Business").objects.create(
        code=CODE,
        name="Barbería Central",
        tagline="Tu corte, a la hora que elijas",
        mode="DARK",
        primary="#d9202b",
        days=hours.days,
        opens_at=hours.opens_at,
        closes_at=hours.closes_at,
        slot_minutes=hours.slot_minutes,
        max_booking_days=hours.max_booking_days,
    )
    for model in models:
        model.objects.update(business=business)


class Migration(migrations.Migration):
    dependencies = [
        ("businesses", "0001_initial"),
        ("accounts", "0004_user_business"),
        ("services", "0002_service_business"),
        ("faq", "0002_faqitem_business"),
        ("appointments", "0004_appointment_business"),
    ]
    # Without a way back: the hours no longer have where to return. Restore a backup.
    operations = [migrations.RunPython(adopt)]

from django.db import migrations

CERTS = [
    ("NADCAP", "Aerospace Special Process Accreditation"),
    ("AS9120", "Aerospace Distribution Quality"),
    ("AS9110", "Aerospace Maintenance Quality"),
    ("ISO 27001", "Information Security Management"),
    ("EN 9100", "European Aerospace Quality"),
]


def seed(apps, schema_editor):
    Cert = apps.get_model("b2b", "Certification")
    start = Cert.objects.count()
    for i, (code, name) in enumerate(CERTS):
        Cert.objects.get_or_create(code=code, defaults={"name": name, "order": start + i})


class Migration(migrations.Migration):
    dependencies = [("b2b", "0003_international_directory_opportunities")]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]

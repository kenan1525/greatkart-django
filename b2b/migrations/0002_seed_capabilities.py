from django.db import migrations

CAPABILITIES = [
    ("cnc-machining", "CNC Talaşlı İmalat", "CNC Machining"),
    ("tooling-molds", "Kalıp ve Takımhane", "Tooling & Molds"),
    ("munition-packaging", "Mühimmat Ambalajı / Sandığı", "Munition Packaging & Crates"),
    ("plastic-parts", "Plastik Aksam", "Plastic Parts"),
    ("metal-parts", "Metal Aksam / Sac İşleme", "Metal Parts & Sheet Fabrication"),
    ("electronics", "Elektronik / Kablaj", "Electronics & Wiring"),
    ("ballistics", "Balistik Koruma", "Ballistic Protection"),
    ("surface-treatment", "Yüzey İşlem / Kaplama", "Surface Treatment & Coating"),
    ("casting-forging", "Döküm / Dövme", "Casting & Forging"),
    ("testing-qa", "Test ve Kalite Kontrol", "Testing & Quality Control"),
]
CERTS = [
    ("ISO 9001", "Quality Management"), ("AS9100", "Aerospace Quality"), ("AQAP-2110", "NATO Quality Assurance"),
    ("AQAP-2120", "NATO Quality Assurance (Production)"), ("ISO 14001", "Environmental Management"),
    ("ISO 45001", "Occupational Health & Safety"), ("Güvenlik Belgesi / FSC", "Facility Security Clearance"),
    ("TSE", "Turkish Standards Institution"),
]


def seed(apps, schema_editor):
    Cap, Cert = apps.get_model("b2b", "Capability"), apps.get_model("b2b", "Certification")
    for i, (slug, tr, en) in enumerate(CAPABILITIES):
        Cap.objects.get_or_create(slug=slug, defaults={"name_tr": tr, "name_en": en, "order": i})
    for i, (code, name) in enumerate(CERTS):
        Cert.objects.get_or_create(code=code, defaults={"name": name, "order": i})


class Migration(migrations.Migration):
    dependencies = [("b2b", "0001_initial")]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]

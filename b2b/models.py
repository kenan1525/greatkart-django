import secrets

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify

from .choices import COUNTRY_CHOICES, INDUSTRY_CHOICES
from .validators import validate_http_url, validate_upload


class Capability(models.Model):
    """Manufacturing / service capability a subcontractor can declare (admin managed)."""

    slug = models.SlugField(unique=True)
    name_tr = models.CharField(max_length=120)
    name_en = models.CharField(max_length=120)
    order = models.PositiveSmallIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["order", "name_en"]
        verbose_name_plural = "capabilities"

    def __str__(self):
        return f"{self.name_tr} / {self.name_en}"

    def name(self, lang):
        return self.name_tr if lang == "tr" else self.name_en


class Certification(models.Model):
    code = models.CharField(max_length=40, unique=True)
    name = models.CharField(max_length=160, blank=True)
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["order", "code"]

    def __str__(self):
        return self.code


class SubcontractorProfile(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending review / İnceleniyor"
        APPROVED = "approved", "Approved / Onaylı"
        REJECTED = "rejected", "Rejected / Reddedildi"
        SUSPENDED = "suspended", "Suspended / Askıda"

    class Size(models.TextChoices):
        S = "1-10", "1-10"
        M = "11-50", "11-50"
        L = "51-250", "51-250"
        XL = "250+", "250+"

    owner = models.OneToOneField(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="subcontractor_profile"
    )
    company_name = models.CharField(max_length=160)
    slug = models.SlugField(max_length=180, unique=True, blank=True)
    city = models.CharField(max_length=80)
    province = models.CharField(max_length=80, blank=True)
    country = models.CharField(max_length=2, choices=COUNTRY_CHOICES, default="TR", db_index=True)
    industry = models.CharField(max_length=24, choices=INDUSTRY_CHOICES, blank=True, db_index=True)
    website = models.URLField(blank=True, validators=[validate_http_url])
    description = models.TextField(blank=True, help_text="Public. TR or EN.")
    capabilities_note = models.TextField(blank=True, help_text="Public. Production & engineering capabilities, free text.")
    capabilities = models.ManyToManyField(Capability, related_name="profiles", blank=True)
    certifications = models.ManyToManyField(Certification, related_name="profiles", blank=True)
    machine_park = models.TextField(blank=True, help_text="Machines / equipment list (public).")
    monthly_capacity = models.CharField(max_length=200, blank=True, help_text="e.g. 5.000 parts/month, 3-axis & 5-axis")
    employee_range = models.CharField(max_length=10, choices=Size.choices, blank=True)

    # Private: never rendered on public pages.
    tax_number = models.CharField(max_length=20, blank=True)
    address = models.CharField(max_length=255, blank=True)
    contact_name = models.CharField(max_length=120)
    contact_email = models.EmailField()
    contact_phone = models.CharField(max_length=40, blank=True)

    # Compliance information is the company's own declaration, NOT a verified legal certificate.
    eu_based = models.BooleanField(default=False, help_text="Company states it is headquartered in the EU (self-declared).")
    export_control_declared = models.BooleanField(
        default=False, help_text="Company declares it operates under applicable export-control rules (self-declared).")
    eu_compliance_note = models.TextField(blank=True, help_text="Public. Company's own statement / assessment note, not a legal certificate.")

    # Set by DEVTÜRKS staff only. Means the listing details were reviewed; NOT an audit, endorsement or legal approval.
    is_verified = models.BooleanField(default=False, db_index=True)

    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING, db_index=True)
    admin_notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["company_name"]

    def __str__(self):
        return self.company_name

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.company_name.replace("ı", "i").replace("İ", "i"))[:150] or "firma"
            slug, n = base, 2
            while SubcontractorProfile.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug, n = f"{base}-{n}", n + 1
            self.slug = slug
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("b2b:network_detail", args=[self.slug])

    @property
    def is_public(self):
        return self.status == self.Status.APPROVED


class SubcontractorDocument(models.Model):
    class Kind(models.TextChoices):
        CERT = "cert", "Certificate / Belge"
        CATALOG = "catalog", "Catalogue / Katalog"
        FACILITY = "facility", "Facility / Tesis"
        OTHER = "other", "Other / Diğer"

    profile = models.ForeignKey(SubcontractorProfile, on_delete=models.CASCADE, related_name="documents")
    kind = models.CharField(max_length=10, choices=Kind.choices, default=Kind.CERT)
    title = models.CharField(max_length=120)
    file = models.FileField(upload_to="b2b/documents/%Y/%m/", validators=[validate_upload])
    verified = models.BooleanField(default=False, help_text="Checked by DEVTÜRKS staff.")
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-uploaded_at"]

    def __str__(self):
        return self.title


def _new_reference():
    return f"RFQ-{timezone.now():%Y}-{secrets.token_hex(3).upper()}"


class SourcingRequest(models.Model):
    """Foreign buyer / representative RFQ. Intermediary service only: no price, no payment, no sale."""

    class Category(models.TextChoices):
        PARTS = "parts", "Spare parts & components / Yedek parça ve komponent"
        MACHINING = "machining", "Machined / fabricated parts / İşlenmiş-imal parça"
        PACKAGING = "packaging", "Packaging & crates / Ambalaj ve sandık"
        ELECTRONICS = "electronics", "Electronics & optics / Elektronik ve optik"
        PROTECTION = "protection", "Protective & ballistic equipment / Koruyucu ve balistik ekipman"
        MUNITIONS = "munitions", "Ammunition-related items / Mühimmat ile ilgili ürünler"
        EQUIPMENT = "equipment", "Equipment & vehicles / Ekipman ve araç"
        SERVICES = "services", "Logistics & consulting / Lojistik ve danışmanlık"
        OTHER = "other", "Other / Diğer"

    class LicenseStatus(models.TextChoices):
        HAVE = "have", "Buyer holds / will obtain required import licences & end-user documents"
        UNSURE = "unsure", "Not sure yet, need guidance"
        NA = "na", "Not applicable (non-controlled items)"

    class Status(models.TextChoices):
        NEW = "new", "New / Yeni"
        COMPLIANCE = "compliance", "Compliance review / Uyum incelemesi"
        MATCHING = "matching", "Sourcing in progress / Tedarik araştırması"
        DONE = "done", "Closed - handled / Kapandı"
        DECLINED = "declined", "Declined / Reddedildi"

    reference = models.CharField(max_length=24, unique=True, default=_new_reference, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)

    company_name = models.CharField(max_length=160)
    contact_name = models.CharField(max_length=120)
    contact_email = models.EmailField()
    contact_phone = models.CharField(max_length=40, blank=True)
    country = models.CharField(max_length=80)
    website = models.URLField(blank=True)

    # Optional targeting (directory -> RFQ, or free choice of market / sector)
    target_country = models.CharField(max_length=2, choices=COUNTRY_CHOICES, blank=True)
    target_industry = models.CharField(max_length=24, choices=INDUSTRY_CHOICES, blank=True)
    target_profile = models.ForeignKey(
        "SubcontractorProfile", null=True, blank=True, on_delete=models.SET_NULL, related_name="rfqs")

    category = models.CharField(max_length=15, choices=Category.choices)
    title = models.CharField(max_length=160)
    description = models.TextField(help_text="Technical specification / intent note.")
    quantity = models.CharField(max_length=120, blank=True)
    target_date = models.DateField(null=True, blank=True)
    destination_country = models.CharField(max_length=80)
    end_use = models.TextField(help_text="Declared end use and end user.")
    license_status = models.CharField(max_length=10, choices=LicenseStatus.choices)
    attachment = models.FileField(upload_to="b2b/rfq/%Y/%m/", blank=True, validators=[validate_upload])

    accepted_terms = models.BooleanField(default=False)
    language = models.CharField(max_length=2, default="en")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.NEW, db_index=True)
    admin_notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.reference} - {self.company_name}"


class Opportunity(models.Model):
    """Public supplier calls / business opportunities. Admin curated; external calls always point to the official source."""

    class SourceType(models.TextChoices):
        DEVTURKS = "devturks_rfq", "DevTürks RFQ"
        EXTERNAL = "external_call", "External Official Call"

    title = models.CharField(max_length=200)
    source_type = models.CharField(max_length=14, choices=SourceType.choices, default=SourceType.EXTERNAL, db_index=True)
    issuer = models.CharField(max_length=160, blank=True, help_text="Prime contractor / agency that published the call.")
    summary = models.TextField(blank=True, help_text="Short public summary (TR or EN).")
    country = models.CharField(max_length=2, choices=COUNTRY_CHOICES, default="XX", db_index=True)
    industry = models.CharField(max_length=24, choices=INDUSTRY_CHOICES, blank=True, db_index=True)
    deadline = models.DateField(null=True, blank=True)
    source_url = models.URLField(max_length=500, blank=True, validators=[validate_http_url],
                                 help_text="Official application / call page. Required for external calls.")
    is_published = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["deadline", "-created_at"]
        verbose_name_plural = "opportunities"

    def __str__(self):
        return self.title

    def clean(self):
        from django.core.exceptions import ValidationError
        if self.source_type == self.SourceType.EXTERNAL and not self.source_url:
            raise ValidationError({"source_url": "An official source link is required for external calls."})

    @property
    def is_external(self):
        return self.source_type == self.SourceType.EXTERNAL

    @property
    def is_open(self):
        return self.deadline is None or self.deadline >= timezone.localdate()

    @classmethod
    def open_published(cls):
        today = timezone.localdate()
        return cls.objects.filter(is_published=True).filter(Q(deadline__isnull=True) | Q(deadline__gte=today))

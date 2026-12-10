from django import forms

from .models import Capability, SourcingRequest, SubcontractorDocument, SubcontractorProfile

# field -> (Turkish, English)
RFQ_LABELS = {
    "company_name": ("Şirket / Kurum", "Company / Organisation"),
    "contact_name": ("Yetkili adı", "Contact person"),
    "contact_email": ("E-posta", "Email"),
    "contact_phone": ("Telefon", "Phone"),
    "country": ("Ülke", "Country"),
    "website": ("Web sitesi", "Website"),
    "target_country": ("Hedef ülke (isteğe bağlı)", "Target country (optional)"),
    "target_industry": ("Hedef sektör (isteğe bağlı)", "Target sector (optional)"),
    "category": ("Talep kategorisi", "Request category"),
    "title": ("Talep başlığı", "Request title"),
    "description": ("Teknik şartname / niyet notu", "Technical specification / intent note"),
    "quantity": ("Miktar", "Quantity"),
    "target_date": ("Hedef teslim tarihi", "Target delivery date"),
    "destination_country": ("Teslimat ülkesi", "Destination country"),
    "end_use": ("Nihai kullanım ve nihai kullanıcı beyanı", "End-use and end-user declaration"),
    "license_status": ("İzin / lisans durumu", "Licence / permit status"),
    "attachment": ("Ek dosya (şartname, çizim)", "Attachment (spec, drawing)"),
}

PROFILE_LABELS = {
    "company_name": ("Firma adı", "Company name"),
    "city": ("Şehir", "City"),
    "country": ("Ülke", "Country"),
    "industry": ("Ana sektör", "Primary sector"),
    "province": ("İlçe / bölge", "District / region"),
    "website": ("Web sitesi", "Website"),
    "description": ("Firma tanıtımı", "Company description"),
    "capabilities": ("Üretim / hizmet kapasiteleri", "Capabilities"),
    "certifications": ("Belgeler / sertifikalar", "Certifications"),
    "capabilities_note": ("Üretim ve mühendislik kabiliyetleri (serbest metin)", "Production & engineering capabilities (free text)"),
    "eu_based": ("AB merkezli olduğumu beyan ediyorum", "I declare the company is EU-based"),
    "export_control_declared": ("İhracat kontrolü / mevzuat uyumu beyanım var", "I make an export-control / regulatory compliance declaration"),
    "eu_compliance_note": ("Uyum notu (firma beyanı; hukuki sertifika değildir)", "Compliance note (company statement; not a legal certificate)"),
    "machine_park": ("Makine parkuru", "Machine park"),
    "monthly_capacity": ("Aylık kapasite", "Monthly capacity"),
    "employee_range": ("Çalışan sayısı", "Employees"),
    "tax_number": ("Vergi no (gizli)", "Tax number (private)"),
    "address": ("Adres (gizli)", "Address (private)"),
    "contact_name": ("Yetkili adı (gizli)", "Contact person (private)"),
    "contact_email": ("E-posta (gizli)", "Email (private)"),
    "contact_phone": ("Telefon (gizli)", "Phone (private)"),
}

DOC_LABELS = {
    "kind": ("Belge türü", "Document type"),
    "title": ("Başlık", "Title"),
    "file": ("Dosya (PDF/JPG/PNG/DWG… en fazla 10 MB)", "File (PDF/JPG/PNG/DWG… max 10 MB)"),
}


class LocalizedFormMixin:
    labels_i18n = {}

    def __init__(self, *args, lang="tr", **kwargs):
        super().__init__(*args, **kwargs)
        idx = 0 if lang == "tr" else 1
        for name, field in self.fields.items():
            if name in self.labels_i18n:
                field.label = self.labels_i18n[name][idx]
            widget = field.widget
            if isinstance(widget, (forms.CheckboxSelectMultiple, forms.CheckboxInput)):
                continue
            css = "form-control-file" if isinstance(widget, forms.ClearableFileInput) else "form-control"
            if isinstance(widget, forms.Select):
                css = "form-control custom-select"
            widget.attrs["class"] = css


class SourcingRequestForm(LocalizedFormMixin, forms.ModelForm):
    labels_i18n = RFQ_LABELS
    # Honeypot: real users never see or fill this.
    website_url_confirm = forms.CharField(required=False, widget=forms.TextInput(attrs={"tabindex": "-1", "autocomplete": "off"}))
    accepted_terms = forms.BooleanField(required=True)
    # Slug of a directory company this RFQ is aimed at (validated in the view; only approved profiles count).
    target = forms.CharField(required=False, max_length=180, widget=forms.HiddenInput)

    class Meta:
        model = SourcingRequest
        fields = [
            "company_name", "contact_name", "contact_email", "contact_phone", "country", "website",
            "target_country", "target_industry", "category", "title", "description", "quantity", "target_date", "destination_country",
            "end_use", "license_status", "attachment", "accepted_terms",
        ]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 6}),
            "end_use": forms.Textarea(attrs={"rows": 3}),
            "target_date": forms.DateInput(attrs={"type": "date"}),
        }

    def __init__(self, *args, lang="tr", **kwargs):
        super().__init__(*args, lang=lang, **kwargs)
        self.fields["accepted_terms"].label = (
            "Platformun yalnızca ticari aracılık/danışmanlık hizmeti verdiğini, satış yapmadığını ve ihracat/ithalat "
            "izinlerinin (EUC dahil) üretici ile alıcı kurum arasında olduğunu kabul ediyorum."
            if lang == "tr" else
            "I acknowledge that the platform provides commercial intermediary/consulting services only, makes no sale, "
            "and that export/import licences (incl. EUC) are matters between the manufacturer and the buyer entity."
        )
        self.fields["license_status"].label = RFQ_LABELS["license_status"][0 if lang == "tr" else 1]
        self.fields["website_url_confirm"].widget.attrs["style"] = "position:absolute;left:-9999px"
        self.fields["website_url_confirm"].label = ""

    def clean(self):
        data = super().clean()
        if data.get("website_url_confirm"):
            raise forms.ValidationError("Spam detected.")
        return data


class SubcontractorProfileForm(LocalizedFormMixin, forms.ModelForm):
    labels_i18n = PROFILE_LABELS

    class Meta:
        model = SubcontractorProfile
        fields = [
            "company_name", "country", "city", "province", "industry", "website", "description",
            "capabilities", "capabilities_note", "certifications", "eu_based", "export_control_declared",
            "eu_compliance_note", "machine_park", "monthly_capacity", "employee_range", "tax_number", "address",
            "contact_name", "contact_email", "contact_phone",
        ]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 4}),
            "machine_park": forms.Textarea(attrs={"rows": 4}),
            "capabilities_note": forms.Textarea(attrs={"rows": 3}),
            "eu_compliance_note": forms.Textarea(attrs={"rows": 3}),
            "capabilities": forms.CheckboxSelectMultiple,
            "certifications": forms.CheckboxSelectMultiple,
        }

    def __init__(self, *args, lang="tr", **kwargs):
        super().__init__(*args, lang=lang, **kwargs)
        # Country is preselected (TR) in the UI; a client that omits it falls back to the model default.
        self.fields["country"].required = False
        self.fields["capabilities"].queryset = Capability.objects.filter(is_active=True)
        self.fields["capabilities"].label_from_instance = lambda c: c.name(lang)

    def clean_country(self):
        return self.cleaned_data.get("country") or "TR"


class DocumentForm(LocalizedFormMixin, forms.ModelForm):
    labels_i18n = DOC_LABELS

    class Meta:
        model = SubcontractorDocument
        fields = ["kind", "title", "file"]

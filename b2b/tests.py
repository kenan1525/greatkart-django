from datetime import date

from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from unittest import mock
from django.urls import reverse

from accounts.models import Account

from .models import Capability, Certification, SourcingRequest, SubcontractorProfile

RFQ = {
    "company_name": "Acme Defence", "contact_name": "J. Doe", "contact_email": "j@acme.example",
    "country": "Examplestan", "category": "parts", "title": "Track pins", "description": "Spec...",
    "destination_country": "Examplestan", "end_use": "Ministry of Defence, fleet maintenance",
    "license_status": "unsure", "accepted_terms": "on",
}


class RFQTests(TestCase):
    @override_settings(RFQ_NOTIFY_EMAILS=["ops@devturks.example"])
    def test_submit_ok_and_mails_admin(self):
        r = self.client.post(reverse("b2b:rfq_new"), RFQ)
        self.assertRedirects(r, reverse("b2b:rfq_thanks"), fetch_redirect_response=False)
        obj = SourcingRequest.objects.get()
        self.assertTrue(obj.reference.startswith("RFQ-"))
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["ops@devturks.example"])
        self.assertEqual(mail.outbox[0].reply_to, ["j@acme.example"])
        self.assertIn(obj.reference, mail.outbox[0].subject)
        self.assertContains(self.client.get(reverse("b2b:rfq_thanks")), obj.reference)

    @override_settings(RFQ_NOTIFY_EMAILS=[])
    def test_no_recipients_still_saves(self):
        r = self.client.post(reverse("b2b:rfq_new"), RFQ)
        self.assertRedirects(r, reverse("b2b:rfq_thanks"), fetch_redirect_response=False)
        self.assertEqual(SourcingRequest.objects.count(), 1)
        self.assertEqual(len(mail.outbox), 0)

    @override_settings(RFQ_NOTIFY_EMAILS=["ops@devturks.example"])
    def test_mail_failure_still_saves(self):
        with mock.patch("django.core.mail.EmailMessage.send", side_effect=OSError("smtp down")):
            r = self.client.post(reverse("b2b:rfq_new"), RFQ)
        self.assertRedirects(r, reverse("b2b:rfq_thanks"), fetch_redirect_response=False)
        self.assertEqual(SourcingRequest.objects.count(), 1)

    @override_settings(RFQ_NOTIFY_EMAILS=["ops@devturks.example"])
    def test_newline_in_company_name_does_not_break_mail(self):
        self.client.post(reverse("b2b:rfq_new"), {**RFQ, "company_name": "Acme\nBcc: x@evil.example"})
        self.assertEqual(len(mail.outbox), 1)
        self.assertNotIn("\n", mail.outbox[0].subject)

    def test_requires_terms(self):
        data = {**RFQ}; data.pop("accepted_terms")
        self.assertEqual(self.client.post(reverse("b2b:rfq_new"), data).status_code, 200)
        self.assertEqual(SourcingRequest.objects.count(), 0)

    def test_honeypot_blocks(self):
        self.client.post(reverse("b2b:rfq_new"), {**RFQ, "website_url_confirm": "http://spam"})
        self.assertEqual(SourcingRequest.objects.count(), 0)

    def test_bad_upload_rejected(self):
        f = SimpleUploadedFile("evil.exe", b"MZ")
        self.client.post(reverse("b2b:rfq_new"), {**RFQ, "attachment": f})
        self.assertEqual(SourcingRequest.objects.count(), 0)

    def test_thanks_without_submission_redirects(self):
        self.assertRedirects(self.client.get(reverse("b2b:rfq_thanks")), reverse("b2b:rfq_new"))


class LangTests(TestCase):
    def test_switch(self):
        self.assertContains(self.client.get(reverse("b2b:landing")), "Talep Gönder")
        self.client.get(reverse("b2b:set_lang", args=["en"]))
        self.assertContains(self.client.get(reverse("b2b:landing")), "Submit a Request")

    def test_open_redirect_blocked(self):
        r = self.client.get(reverse("b2b:set_lang", args=["en"]) + "?next=https://evil.example/")
        self.assertRedirects(r, reverse("b2b:landing"))


class NetworkTests(TestCase):
    def setUp(self):
        self.user = Account.objects.create_user("A", "B", "ab", "ab@x.example", "pw12345!")
        self.user.is_active = True; self.user.save()

    def _profile_data(self):
        cap = Capability.objects.get(slug="cnc-machining")
        return {"company_name": "Kayseri CNC", "city": "Kayseri", "contact_name": "A B",
                "contact_email": "ab@x.example", "capabilities": [cap.pk]}

    def test_seed_present(self):
        self.assertTrue(Capability.objects.filter(slug="cnc-machining").exists())

    def test_register_requires_login(self):
        r = self.client.get(reverse("b2b:profile_edit"))
        self.assertEqual(r.status_code, 302); self.assertIn("/accounts/login/", r["Location"])

    def test_profile_pending_hidden_then_approved_visible_without_private_data(self):
        self.client.force_login(self.user)
        self.client.post(reverse("b2b:profile_edit"), {**self._profile_data(), "tax_number": "1234567890"})
        p = SubcontractorProfile.objects.get()
        self.assertEqual(p.status, "pending")
        self.assertEqual(self.client.get(p.get_absolute_url()).status_code, 404)
        self.assertNotContains(self.client.get(reverse("b2b:network_list")), "Kayseri CNC")
        p.status = "approved"; p.save()
        page = self.client.get(p.get_absolute_url())
        self.assertContains(page, "Kayseri CNC")
        for secret in ("1234567890", "ab@x.example"):
            self.assertNotContains(page, secret)
        self.assertContains(self.client.get(reverse("b2b:network_list") + "?cap=cnc-machining"), "Kayseri CNC")
        self.assertNotContains(self.client.get(reverse("b2b:network_list") + "?cap=ballistics"), "Kayseri CNC")

    def test_edit_of_approved_profile_returns_to_pending(self):
        self.client.force_login(self.user)
        self.client.post(reverse("b2b:profile_edit"), self._profile_data())
        SubcontractorProfile.objects.update(status="approved")
        self.client.post(reverse("b2b:profile_edit"), {**self._profile_data(), "city": "Ankara"})
        self.assertEqual(SubcontractorProfile.objects.get().status, "pending")

    def test_document_only_listed_when_verified_and_owner_scoped(self):
        self.client.force_login(self.user)
        self.client.post(reverse("b2b:profile_edit"), self._profile_data())
        f = SimpleUploadedFile("iso.pdf", b"%PDF-1.4", content_type="application/pdf")
        self.client.post(reverse("b2b:document_add"), {"kind": "cert", "title": "ISO cert", "file": f})
        p = SubcontractorProfile.objects.get(); p.status = "approved"; p.save()
        self.assertNotContains(self.client.get(p.get_absolute_url()), "ISO cert")
        p.documents.update(verified=True)
        self.assertContains(self.client.get(p.get_absolute_url()), "ISO cert")
        # another user cannot delete it
        other = Account.objects.create_user("C", "D", "cd", "cd@x.example", "pw12345!")
        other.is_active = True; other.save(); self.client.force_login(other)
        self.client.post(reverse("b2b:document_delete", args=[p.documents.first().pk]))
        self.assertEqual(p.documents.count(), 1)


class ExistingRoutesTests(TestCase):
    def test_home_and_store_still_work(self):
        for name in ("home", "store"):
            self.assertEqual(self.client.get(reverse(name)).status_code, 200)


S3_OVERRIDES = dict(
    AWS_ACCESS_KEY_ID="AKIATESTTESTTESTTEST", AWS_SECRET_ACCESS_KEY="secret", AWS_STORAGE_BUCKET_NAME="test-bucket",
    AWS_S3_REGION_NAME="eu-north-1", AWS_S3_SIGNATURE_VERSION="s3v4",
    AWS_S3_ENDPOINT_URL="https://s3.eu-north-1.amazonaws.com", AWS_S3_ADDRESSING_STYLE="virtual", AWS_QUERYSTRING_EXPIRE=3600,
    AWS_S3_FILE_OVERWRITE=False, AWS_DEFAULT_ACL=None, AWS_PRIVATE_PREFIXES=("b2b/",),
    STORAGES={
        "default": {"BACKEND": "greatkart.storage.MediaS3Storage"},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    },
)


@override_settings(**S3_OVERRIDES)
class S3StorageTests(TestCase):
    def test_public_vs_private_urls(self):
        from greatkart.storage import MediaS3Storage
        st = MediaS3Storage()
        pub = st.url("photos/products/a b.jpg")
        self.assertEqual(pub, "https://test-bucket.s3.eu-north-1.amazonaws.com/photos/products/a%20b.jpg")
        priv = st.url("b2b/rfq/2026/12/spec.pdf")
        self.assertIn("X-Amz-Signature=", priv)
        self.assertIn("X-Amz-Expires=3600", priv)
        self.assertTrue(priv.startswith("https://test-bucket.s3.eu-north-1.amazonaws.com/b2b/rfq/2026/12/spec.pdf?"))

    def test_rfq_attachment_goes_to_s3_and_is_private(self):
        from greatkart.storage import MediaS3Storage
        saved = {}

        def fake_save(self, name, content):
            saved[name] = content.read()
            return name

        with mock.patch.object(MediaS3Storage, "_save", fake_save), \
                mock.patch.object(MediaS3Storage, "exists", return_value=False):
            data = {**RFQ, "attachment": SimpleUploadedFile("spec.pdf", b"%PDF-1.4 test", content_type="application/pdf")}
            r = self.client.post(reverse("b2b:rfq_new"), data)
            self.assertRedirects(r, reverse("b2b:rfq_thanks"), fetch_redirect_response=False)
            obj = SourcingRequest.objects.get()
            self.assertTrue(obj.attachment.name.startswith("b2b/rfq/"))
            self.assertEqual(list(saved), [obj.attachment.name])
            self.assertIn("X-Amz-Signature=", obj.attachment.url)


# ---------------------------------------------------------------- international directory / radar
from datetime import timedelta

from django.utils import timezone

from .models import Opportunity


def _company(name, **kw):
    base = dict(company_name=name, city="X", contact_name="C", contact_email="c@x.example", status="approved")
    base.update(kw)
    return SubcontractorProfile.objects.create(**base)


class DirectoryFilterTests(TestCase):
    def setUp(self):
        self.de = _company("Alpha GmbH", country="DE", industry="aerospace", website="https://alpha.example",
                           is_verified=True, capabilities_note="five-axis titanium milling")
        self.tr = _company("Beta Makine", country="TR", industry="precision_cnc")
        self.pending = _company("Hidden Ltd", country="DE", industry="aerospace", status="pending")
        self.cert = Certification.objects.get(code="NADCAP")
        self.de.certifications.add(self.cert)
        self.url = reverse("b2b:network_list")

    def test_new_fields_and_seed(self):
        self.assertEqual(self.tr.country, "TR")
        self.assertFalse(self.tr.is_verified)
        self.assertTrue(Certification.objects.filter(code="NADCAP").exists())

    def test_country_industry_cert_verified_keyword_filters(self):
        def names(**params):
            r = self.client.get(self.url, params)
            return {p.company_name for p in r.context["page"]}
        self.assertEqual(names(), {"Alpha GmbH", "Beta Makine"})
        self.assertEqual(names(country="DE"), {"Alpha GmbH"})
        self.assertEqual(names(industry="precision_cnc"), {"Beta Makine"})
        self.assertEqual(names(cert="NADCAP"), {"Alpha GmbH"})
        self.assertEqual(names(verified="1"), {"Alpha GmbH"})
        self.assertEqual(names(verified="0"), {"Beta Makine"})
        self.assertEqual(names(q="titanium"), {"Alpha GmbH"})
        self.assertEqual(names(country="DE", verified="0"), set())

    def test_unapproved_never_listed(self):
        self.assertNotContains(self.client.get(self.url), "Hidden Ltd")
        self.assertEqual(self.client.get(reverse("b2b:network_detail", args=[self.pending.slug])).status_code, 404)

    def test_card_links_official_site_and_rfq(self):
        page = self.client.get(self.url)
        self.assertContains(page, 'href="https://alpha.example"')
        self.assertContains(page, "noopener")
        self.assertContains(page, f"{reverse('b2b:rfq_new')}?to={self.de.slug}")
        self.assertContains(page, "Doğrulanmış")
        self.assertContains(page, "Doğrulanmamış")

    def test_detail_declares_not_legal_certificate(self):
        self.de.eu_based = True; self.de.export_control_declared = True
        self.de.eu_compliance_note = "Self-assessed under EU dual-use regulation"; self.de.save()
        page = self.client.get(self.de.get_absolute_url())
        self.assertContains(page, "Self-assessed under EU dual-use regulation")
        self.assertContains(page, "doğrulanmış bir hukuki sertifika değildir")
        self.client.get(reverse("b2b:set_lang", args=["en"]))
        self.assertContains(self.client.get(self.de.get_absolute_url()), "not a verified legal certificate")

    def test_javascript_website_rejected(self):
        from django.core.exceptions import ValidationError
        p = _company("Evil", website="javascript:alert(1)")
        with self.assertRaises(ValidationError):
            p.full_clean()
        p.website = "ftp://x.example/a"
        with self.assertRaises(ValidationError):
            p.full_clean()

    def test_owner_cannot_self_verify_and_edit_clears_verification(self):
        user = Account.objects.create_user("A", "B", "ab", "ab@x.example", "pw12345!")
        user.is_active = True; user.save()
        self.client.force_login(user)
        data = {"company_name": "Own Co", "country": "PL", "city": "Gdańsk", "contact_name": "A",
                "contact_email": "ab@x.example", "is_verified": "on"}
        self.client.post(reverse("b2b:profile_edit"), data)
        p = SubcontractorProfile.objects.get(owner=user)
        self.assertEqual(p.country, "PL")
        self.assertFalse(p.is_verified)
        SubcontractorProfile.objects.filter(pk=p.pk).update(status="approved", is_verified=True)
        self.client.post(reverse("b2b:profile_edit"), {**data, "city": "Gdynia"})
        p.refresh_from_db()
        self.assertEqual((p.status, p.is_verified), ("pending", False))


class RFQTargetingTests(TestCase):
    def setUp(self):
        self.co = _company("Alpha GmbH", country="DE", industry="aerospace")
        self.pending = _company("Hidden", status="pending")

    def test_prefill_from_company(self):
        r = self.client.get(reverse("b2b:rfq_new"), {"to": self.co.slug})
        self.assertContains(r, "Alpha GmbH")
        form = r.context["form"]
        self.assertEqual(form.initial["target"], self.co.slug)
        self.assertEqual(form.initial["target_country"], "DE")

    def test_unapproved_target_ignored(self):
        r = self.client.get(reverse("b2b:rfq_new"), {"to": self.pending.slug})
        self.assertNotContains(r, "Hidden")

    @override_settings(RFQ_NOTIFY_EMAILS=["ops@devturks.example"])
    def test_submit_stores_target_and_still_mails(self):
        self.client.post(reverse("b2b:rfq_new"), {**RFQ, "target": self.co.slug})
        obj = SourcingRequest.objects.get()
        self.assertEqual((obj.target_profile, obj.target_country, obj.target_industry), (self.co, "DE", "aerospace"))
        self.assertIn("Alpha GmbH", mail.outbox[0].body)

    def test_submit_without_target_still_works_and_pending_target_not_stored(self):
        self.client.post(reverse("b2b:rfq_new"), {**RFQ, "target_country": "FR"})
        self.client.post(reverse("b2b:rfq_new"), {**RFQ, "title": "Two", "target": self.pending.slug})
        a, b = SourcingRequest.objects.order_by("id")
        self.assertEqual((a.target_country, a.target_profile), ("FR", None))
        self.assertIsNone(b.target_profile)

    def test_bad_target_country_rejected(self):
        self.client.post(reverse("b2b:rfq_new"), {**RFQ, "target_country": "ZZ"})
        self.assertEqual(SourcingRequest.objects.count(), 0)


class OpportunityTests(TestCase):
    def setUp(self):
        today = timezone.localdate()
        self.ext = Opportunity.objects.create(
            title="Prime call: landing gear brackets", source_type="external_call", issuer="Prime Corp",
            country="FR", industry="aerospace", deadline=today + timedelta(days=10),
            source_url="https://primes.example/call/1", is_published=True)
        self.own = Opportunity.objects.create(title="DevTürks harness RFQ", source_type="devturks_rfq",
                                              country="TR", industry="electronics_avionics", is_published=True)
        self.old = Opportunity.objects.create(title="Expired call", source_type="external_call", country="DE",
                                              deadline=today - timedelta(days=1), source_url="https://o.example/x", is_published=True)
        self.draft = Opportunity.objects.create(title="Draft call", source_type="external_call", country="DE",
                                                source_url="https://o.example/d", is_published=False)
        self.url = reverse("b2b:opportunities")

    def _titles(self, **params):
        return {o.title for o in self.client.get(self.url, params).context["page"]}

    def test_listing_hides_expired_and_unpublished(self):
        self.assertEqual(self._titles(), {self.ext.title, self.own.title})
        self.assertIn("Expired call", self._titles(show="all"))
        self.assertNotIn("Draft call", self._titles(show="all"))

    def test_filters(self):
        self.assertEqual(self._titles(country="FR"), {self.ext.title})
        self.assertEqual(self._titles(industry="electronics_avionics"), {self.own.title})
        self.assertEqual(self._titles(source="devturks_rfq"), {self.own.title})
        self.assertEqual(self._titles(q="Prime"), {self.ext.title})

    def test_external_goes_to_official_source_internal_to_rfq(self):
        page = self.client.get(self.url)
        self.assertContains(page, 'href="https://primes.example/call/1"')
        self.assertContains(page, 'rel="nofollow noopener noreferrer"')
        self.assertContains(page, f"{reverse('b2b:rfq_new')}?country=TR")

    def test_external_requires_source_url(self):
        from django.core.exceptions import ValidationError
        with self.assertRaises(ValidationError):
            Opportunity(title="x", source_type="external_call").full_clean()
        with self.assertRaises(ValidationError):
            Opportunity(title="x", source_type="external_call", source_url="javascript:alert(1)").full_clean()

    def test_empty_state_and_language(self):
        Opportunity.objects.all().delete()
        self.assertContains(self.client.get(self.url), "açık fırsat yok")
        self.client.get(reverse("b2b:set_lang", args=["en"]))
        self.assertContains(self.client.get(self.url), "No open opportunities")


class HomeAndNavTests(TestCase):
    def test_home_positioning_tr_en(self):
        _company("Alpha GmbH", country="DE", is_verified=True)
        Opportunity.objects.create(title="Open call", source_type="external_call", country="PL",
                                   source_url="https://o.example/p", is_published=True)
        home = self.client.get(reverse("home"))
        self.assertContains(home, "DEVTÜRKS — Global Defense &amp; Aerospace Network")
        self.assertContains(home, "Discover. Connect. Collaborate.")
        for name in ("Almanya", "Fransa", "İtalya", "Polonya", "Çekya", "Güney Kore", "Birleşik Krallık", "Japonya", "Türkiye"):
            self.assertContains(home, name)
        self.assertContains(home, "Alpha GmbH")
        self.assertContains(home, "Open call")
        self.assertContains(home, f"{reverse('b2b:network_list')}?country=DE")
        self.assertContains(home, "bağımsız bir keşif ve iş geliştirme ağıdır")
        self.client.get(reverse("b2b:set_lang", args=["en"]))
        home = self.client.get(reverse("home"))
        for text in ("Germany", "United Kingdom", "South Korea", "independent discovery and business-development network",
                     "Supplier Directory", "RFQ Center", "Opportunity Radar", "Register My Company", "About Us"):
            self.assertContains(home, text)

    def test_menu_and_footer_in_both_languages(self):
        for lang, labels in (("tr", ["Tedarikçi Rehberi", "RFQ Merkezi", "Fırsat Radarı", "Firmamı Kaydet", "Hakkımızda"]),
                             ("en", ["Supplier Directory", "RFQ Center", "Opportunity Radar", "Register My Company", "About Us"])):
            self.client.get(reverse("b2b:set_lang", args=[lang]))
            page = self.client.get(reverse("about")).content.decode()
            footer = page[page.index("<footer"):]
            for label in labels:
                self.assertIn(label, page)
                self.assertIn(label, footer)
            self.assertIn(reverse("b2b:opportunities"), footer)

    def test_all_pages_render(self):
        for name in ("b2b:landing", "b2b:rfq_new", "b2b:network_list", "b2b:opportunities", "home", "about", "store"):
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)


# ---------------------------------------------------------------- about page + seed command
from io import StringIO

from django.core.management import call_command


class AboutPageTests(TestCase):
    def test_new_positioning_tr_and_en(self):
        tr = self.client.get(reverse("about"))
        self.assertContains(tr, "DEVTÜRKS — Global Defense &amp; Aerospace Network")
        self.assertContains(tr, "Discover. Connect. Collaborate.")
        self.assertContains(tr, "bağımsız")
        self.assertContains(tr, "resmî ya da hukuki bir onay")
        self.assertContains(tr, "doğrulanmış hukuki sertifika yerine geçmez")
        self.assertContains(tr, "faaliyet bazında")
        self.client.get(reverse("b2b:set_lang", args=["en"]))
        en = self.client.get(reverse("about"))
        for text in ("independent, Türkiye-based", "Germany, France, Italy, Poland, Czechia", "South Korea and Japan",
                     "does not imply any official or legal approval", "do not replace a verified legal certificate",
                     "activity-by-activity basis", "Two-Layer RFQ Center", "Opportunity Radar"):
            self.assertContains(en, text)

    def test_old_conflicting_claims_gone(self):
        for lang in ("tr", "en"):
            self.client.get(reverse("b2b:set_lang", args=[lang]))
            html = self.client.get(reverse("about")).content.decode()
            for bad in ("G2G", "B2G", "Government-to-Government", "Devletlerarası", "REPUBLIC OF", "CUMHURİYETİ",
                        "ASELSAN", "BAYKAR", "Ministry of", "Bakanlığı", "Participating Defense"):
                self.assertNotIn(bad, html, bad)


class SeedCommandTests(TestCase):
    def run_seed(self, *args):
        out = StringIO()
        call_command("seed_devturks_initial", *args, stdout=out)
        return out.getvalue()

    def test_creates_and_is_idempotent(self):
        self.run_seed()
        counts = (SubcontractorProfile.objects.count(), Opportunity.objects.count())
        self.assertGreaterEqual(counts[0], 7)
        self.assertEqual(Opportunity.objects.filter(source_type="devturks_rfq").exists(), True)
        self.assertEqual(Opportunity.objects.filter(source_type="external_call").exists(), True)
        self.run_seed()
        self.assertEqual((SubcontractorProfile.objects.count(), Opportunity.objects.count()), counts)
        self.assertEqual(set(SubcontractorProfile.objects.values_list("country", flat=True)) >= {"TR", "DE", "KR", "GB"}, True)

    def test_seed_data_is_safe_and_labelled(self):
        self.run_seed()
        for p in SubcontractorProfile.objects.all():
            self.assertIn("(Sample)", p.company_name)
            self.assertFalse(p.is_verified)
            self.assertEqual(p.website, "")
            p.full_clean()
        for o in Opportunity.objects.all():
            self.assertTrue(o.title.startswith("[Sample"))
            o.full_clean()
            if o.is_external:
                self.assertTrue(o.source_url.startswith("https://"))
                self.assertIsNone(o.deadline)

    def test_pages_show_seed_and_reseed_keeps_admin_edits(self):
        self.run_seed()
        self.assertContains(self.client.get(reverse("b2b:network_list") + "?country=DE"), "Rhein Aerostructures")
        self.assertContains(self.client.get(reverse("b2b:opportunities")), "https://ted.europa.eu/")
        p = SubcontractorProfile.objects.get(company_name__startswith="Rhein")
        p.is_verified = True; p.description = "edited"; p.save()
        self.run_seed()
        p.refresh_from_db()
        self.assertEqual((p.is_verified, p.description), (True, "edited"))

    def test_remove_only_deletes_seed_rows(self):
        real = _company("Real Co", country="TR")
        real_opp = Opportunity.objects.create(title="Real call", source_type="external_call", source_url="https://r.example/", is_published=True)
        self.run_seed()
        self.run_seed("--remove")
        self.assertEqual(list(SubcontractorProfile.objects.all()), [real])
        self.assertEqual(list(Opportunity.objects.all()), [real_opp])


# ---------------------------------------------------------------- deploy: migrations must run on boot
import importlib.util
from pathlib import Path

from django.conf import settings as dj_settings


class BootMigrationTests(TestCase):
    root = Path(dj_settings.BASE_DIR)

    def _conf(self):
        spec = importlib.util.spec_from_file_location("gunicorn_conf_under_test", self.root / "gunicorn.conf.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod

    def test_procfile_single_web_line_migrates_before_gunicorn(self):
        raw = (self.root / "Procfile").read_bytes()
        self.assertNotIn(b"\r", raw)
        lines = [l for l in raw.decode().splitlines() if l.strip()]
        self.assertEqual(len(lines), 1)
        cmd = lines[0]
        self.assertTrue(cmd.startswith("web: "))
        self.assertLess(cmd.index("manage.py migrate --noinput"), cmd.index("gunicorn greatkart.wsgi"))
        self.assertIn("&&", cmd)

    def test_gunicorn_conf_runs_migrate_once_in_master(self):
        conf, server = self._conf(), mock.Mock()
        with mock.patch.dict("os.environ", {}, clear=False), mock.patch("django.core.management.call_command") as cc:
            os_env = __import__("os").environ
            os_env.pop("RUN_MIGRATIONS_ON_BOOT", None)
            conf.on_starting(server)
        cc.assert_called_once_with("migrate", interactive=False, verbosity=1)

    def test_gunicorn_conf_can_be_disabled(self):
        conf, server = self._conf(), mock.Mock()
        with mock.patch.dict("os.environ", {"RUN_MIGRATIONS_ON_BOOT": "0"}), \
                mock.patch("django.core.management.call_command") as cc:
            conf.on_starting(server)
        cc.assert_not_called()

    def test_gunicorn_conf_propagates_migration_failure(self):
        conf, server = self._conf(), mock.Mock()
        with mock.patch.dict("os.environ", {"RUN_MIGRATIONS_ON_BOOT": "1"}), \
                mock.patch("django.core.management.call_command", side_effect=RuntimeError("boom")):
            with self.assertRaises(RuntimeError):
                conf.on_starting(server)

    def test_all_migrations_apply_and_seed_is_rerunnable(self):
        from django.core.management import call_command
        call_command("migrate", interactive=False, verbosity=0)  # no-op on an up-to-date DB
        for _ in range(2):
            call_command("seed_devturks_initial", stdout=StringIO())
        self.assertEqual(SubcontractorProfile.objects.filter(company_name__contains="(Sample)").count(), 7)

from datetime import date

from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from unittest import mock
from django.urls import reverse

from accounts.models import Account

from .models import Capability, SourcingRequest, SubcontractorProfile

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

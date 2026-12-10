import logging

from django.conf import settings
from django.core.mail import EmailMessage
from django.urls import reverse

logger = logging.getLogger(__name__)


def notify_new_rfq(request, rfq):
    """E-mail the configured recipients about a new RFQ.

    Never raises: a mail problem (no recipients, SMTP down, bad credentials)
    must not lose or block the lead, which is already saved.
    Returns True if a message was handed to the mail backend.
    """
    recipients = list(getattr(settings, "RFQ_NOTIFY_EMAILS", []) or [])
    if not recipients:
        logger.warning("RFQ %s saved but no notification recipients configured "
                       "(set RFQ_NOTIFY_EMAILS or ADMINS).", rfq.reference)
        return False
    try:
        admin_url = request.build_absolute_uri(reverse("admin:b2b_sourcingrequest_change", args=[rfq.pk]))
        body = (
            f"Reference: {rfq.reference}\n"
            f"Company: {rfq.company_name} ({rfq.country})\n"
            f"Contact: {rfq.contact_name} <{rfq.contact_email}>\n"
            f"Title: {rfq.title}\n"
            f"Category: {rfq.get_category_display()}\n"
            f"Destination: {rfq.destination_country}\n"
            f"Target: {rfq.target_profile or '-'} / {rfq.target_country or '-'} / {rfq.target_industry or '-'}\n"
            f"Language: {rfq.language}\n\n"
            f"Admin: {admin_url}\n"
        )
        EmailMessage(
            subject=" ".join(f"[DEVTÜRKS RFQ] {rfq.reference} - {rfq.company_name} ({rfq.country})".split()),  # no newlines in headers
            body=body,
            from_email=getattr(settings, "DEFAULT_FROM_EMAIL", None) or None,
            to=recipients,
            reply_to=[rfq.contact_email] if rfq.contact_email else None,
        ).send(fail_silently=False)
        return True
    except Exception:
        logger.exception("RFQ %s saved but notification e-mail failed.", rfq.reference)
        return False

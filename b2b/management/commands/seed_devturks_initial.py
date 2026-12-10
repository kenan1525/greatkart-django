"""Idempotent starter data so the directory and the opportunity radar are not empty on first launch.

    python manage.py seed_devturks_initial            # create what is missing (never overwrites edits)
    python manage.py seed_devturks_initial --remove   # delete only what this command created

IMPORTANT - what this data is:
* Companies are FICTIONAL, clearly labelled "(Sample)", unverified, without website or contact data.
  They only illustrate the profile format per priority country. Replace them with real companies.
* "External Official Call" rows are NOT individual live calls: each one points to the real, public
  home page of an official procurement portal (https URL) where current calls can be browsed.
  They carry no deadline and no invented tender details.
* "DevTürks RFQ" rows are sample requests that route to /b2b/rfq/.
Seeded profiles are tagged with SEED_TAG (private admin notes) and seeded opportunities start with
SAMPLE_PREFIX in the title, so --remove never touches real records.
"""
from django.core.management.base import BaseCommand
from django.db import transaction

from b2b.models import Capability, Certification, Opportunity, SubcontractorProfile

SEED_TAG = "seed:devturks_initial"
SAMPLE_PREFIX = "[Sample"

# (name, country, city, industry, capability slugs, certs, description, note)
COMPANIES = [
    ("Anadolu Precision Works (Sample)", "TR", "Kayseri", "precision_cnc", ["cnc-machining", "testing-qa"],
     ["ISO 9001", "AS9100", "AQAP-2110"],
     "Sample profile: 5-axis CNC machining of aerospace-grade aluminium and titanium parts, with in-house CMM inspection.",
     "Sample declaration for illustration only."),
    ("Marmara Avionics Systems (Sample)", "TR", "İstanbul", "electronics_avionics", ["electronics", "testing-qa"],
     ["ISO 9001", "AS9100"],
     "Sample profile: cable harnesses and avionics box-build with environmental test support.", ""),
    ("Rhein Aerostructures (Sample)", "DE", "Hamburg", "aerospace", ["metal-parts", "surface-treatment"],
     ["EN 9100", "NADCAP"],
     "Sample profile: sheet-metal sub-assemblies and special-process coating for aerospace structures.",
     "Sample: company states it is EU-based and applies EU dual-use rules to its activities (illustrative, not a certificate)."),
    ("Wisła Composite Components (Sample)", "PL", "Rzeszów", "materials_composites", ["plastic-parts", "metal-parts"],
     ["ISO 9001", "AS9100"],
     "Sample profile: composite lay-up and bonded assemblies for aerospace interiors.", ""),
    ("Seoul Naval Electronics (Sample)", "KR", "Busan", "maritime_naval", ["electronics", "testing-qa"],
     ["ISO 9001"],
     "Sample profile: ruggedised marine electronics enclosures and sub-assemblies.", ""),
    ("Midlands Tooling & Fixtures (Sample)", "GB", "Coventry", "precision_cnc", ["tooling-molds", "cnc-machining"],
     ["ISO 9001", "AS9100"],
     "Sample profile: jigs, fixtures and precision tooling for aero-engine and airframe suppliers.", ""),
    ("Kansai Advanced Materials (Sample)", "JP", "Osaka", "materials_composites", ["casting-forging", "surface-treatment"],
     ["ISO 9001", "NADCAP"],
     "Sample profile: forged and heat-treated alloy components with special-process capability.", ""),
]

# (title, source_type, issuer, country, industry, source_url, summary)
OPPORTUNITIES = [
    ("[Sample] Browse EU public tenders - TED", "external_call", "Publications Office of the European Union", "XX", "defense_systems",
     "https://ted.europa.eu/",
     "Pointer to the official EU public-procurement portal (Tenders Electronic Daily). Search it for current defence and aerospace supplier calls; apply only there."),
    ("[Sample] Browse UK public tenders - Find a Tender", "external_call", "UK Government", "GB", "aerospace",
     "https://www.find-tender.service.gov.uk/",
     "Pointer to the official UK public-procurement notice service. Search it for current calls; apply only there."),
    ("[Sample] Browse US federal opportunities - SAM.gov", "external_call", "U.S. General Services Administration", "XX", "defense_systems",
     "https://sam.gov/",
     "Pointer to the official US federal contract-opportunity portal. Registration and eligibility rules are set by the portal."),
    ("[Sample] Browse Korean public procurement - KONEPS", "external_call", "Public Procurement Service of Korea", "KR", "maritime_naval",
     "https://www.g2b.go.kr/",
     "Pointer to Korea's official e-procurement portal (Korean-language). Apply only through the portal."),
    ("[Sample RFQ] 5-axis machined brackets, aluminium 7075", "devturks_rfq", "", "TR", "precision_cnc", "",
     "Illustrative DEVTÜRKS RFQ: small-batch machined brackets with CMM report. Respond via the RFQ form."),
    ("[Sample RFQ] Wiring harness assemblies for avionics bay", "devturks_rfq", "", "DE", "electronics_avionics", "",
     "Illustrative DEVTÜRKS RFQ: harness build-to-print with AS9100 quality system. Respond via the RFQ form."),
]


class Command(BaseCommand):
    help = "Create (or with --remove, delete) the sample starter directory profiles and opportunities. Idempotent."

    def add_arguments(self, parser):
        parser.add_argument("--remove", action="store_true", help="Delete only the records created by this command.")

    @transaction.atomic
    def handle(self, *args, **opts):
        if opts["remove"]:
            n1 = SubcontractorProfile.objects.filter(admin_notes=SEED_TAG).delete()[0]
            n2 = Opportunity.objects.filter(title__startswith=SAMPLE_PREFIX).delete()[0]
            self.stdout.write(f"Removed seeded rows (incl. related): {n1} profile-related, {n2} opportunity-related.")
            return

        created_p = created_o = 0
        for name, country, city, industry, caps, certs, desc, note in COMPANIES:
            p, made = SubcontractorProfile.objects.get_or_create(
                company_name=name,
                defaults=dict(country=country, city=city, industry=industry, description=desc,
                              contact_name="DEVTÜRKS Sample", contact_email="sample@devturks.invalid",
                              status=SubcontractorProfile.Status.APPROVED, is_verified=False,
                              eu_compliance_note=note, export_control_declared=bool(note), admin_notes=SEED_TAG),
            )
            if made:
                created_p += 1
                p.capabilities.set(Capability.objects.filter(slug__in=caps))
                p.certifications.set(Certification.objects.filter(code__in=certs))

        for title, stype, issuer, country, industry, url, summary in OPPORTUNITIES:
            _, made = Opportunity.objects.get_or_create(
                title=title, source_type=stype,
                defaults=dict(issuer=issuer, country=country, industry=industry, source_url=url,
                              summary=summary, is_published=True),
            )
            created_o += made

        self.stdout.write(self.style.SUCCESS(
            f"Seed done. New profiles: {created_p}/{len(COMPANIES)}, new opportunities: {created_o}/{len(OPPORTUNITIES)}. "
            "All data is sample/representative; external links are official portal home pages."))

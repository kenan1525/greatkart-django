from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .forms import DocumentForm, SourcingRequestForm, SubcontractorProfileForm
from .i18n import SESSION_KEY, SUPPORTED, get_lang
from .notifications import notify_new_rfq
from .choices import COUNTRIES, INDUSTRIES, PRIORITY_COUNTRIES
from .models import Capability, Certification, Opportunity, SourcingRequest, SubcontractorProfile


def set_lang(request, lang):
    if lang in SUPPORTED:
        request.session[SESSION_KEY] = lang
    nxt = request.GET.get("next", "")
    if not url_has_allowed_host_and_scheme(nxt, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        nxt = reverse("b2b:landing")
    return redirect(nxt)


def landing(request):
    return render(request, "b2b/landing.html", {
        "profile_count": SubcontractorProfile.objects.filter(status=SubcontractorProfile.Status.APPROVED).count(),
        "opportunity_count": Opportunity.open_published().count(),
    })


def _approved_profile(slug):
    if not slug:
        return None
    return SubcontractorProfile.objects.filter(slug=slug, status=SubcontractorProfile.Status.APPROVED).first()


def rfq_new(request):
    lang = get_lang(request)
    if request.method == "POST":
        form = SourcingRequestForm(request.POST, request.FILES, lang=lang)
        if form.is_valid():
            rfq = form.save(commit=False)
            rfq.language = lang
            target = _approved_profile(form.cleaned_data.get("target"))
            if target:
                rfq.target_profile = target
                rfq.target_country = rfq.target_country or target.country
                rfq.target_industry = rfq.target_industry or target.industry
            if request.user.is_authenticated:
                rfq.user = request.user
            rfq.save()
            notify_new_rfq(request, rfq)
            request.session["b2b_last_rfq"] = rfq.reference
            return redirect("b2b:rfq_thanks")
        target = _approved_profile(request.POST.get("target", ""))
    else:
        product = request.GET.get("product", "").strip()[:160]
        note = request.GET.get("note", "").strip()[:1000]
        target = _approved_profile(request.GET.get("to", "").strip()[:180])
        initial = {}
        if product:
            initial["title"] = product
        if note:
            initial["description"] = note
        country = request.GET.get("country", "")
        industry = request.GET.get("industry", "")
        if country in COUNTRIES:
            initial["target_country"] = country
        if industry in INDUSTRIES:
            initial["target_industry"] = industry
        if target:
            initial["target"] = target.slug
            initial.setdefault("target_country", target.country)
            initial.setdefault("target_industry", target.industry)
        form = SourcingRequestForm(lang=lang, initial=initial or None)
    return render(request, "b2b/rfq_form.html", {"form": form, "target_profile": target})


def rfq_thanks(request):
    ref = request.session.pop("b2b_last_rfq", None)
    if not ref:
        return redirect("b2b:rfq_new")
    return render(request, "b2b/rfq_thanks.html", {"reference": ref})


def network_list(request):
    lang = get_lang(request)
    qs = SubcontractorProfile.objects.filter(status=SubcontractorProfile.Status.APPROVED).prefetch_related(
        "capabilities", "certifications"
    )
    cap = request.GET.get("cap", "")
    cert = request.GET.get("cert", "")
    city = request.GET.get("city", "").strip()
    country = request.GET.get("country", "")
    industry = request.GET.get("industry", "")
    verified = request.GET.get("verified", "")
    q = request.GET.get("q", "").strip()[:100]
    if cap:
        qs = qs.filter(capabilities__slug=cap)
    if cert:
        qs = qs.filter(certifications__code=cert)
    if city:
        qs = qs.filter(city__iexact=city)
    if country:
        qs = qs.filter(country=country)
    if industry:
        qs = qs.filter(industry=industry)
    if verified == "1":
        qs = qs.filter(is_verified=True)
    elif verified == "0":
        qs = qs.filter(is_verified=False)
    if q:
        qs = qs.filter(
            Q(company_name__icontains=q) | Q(description__icontains=q) | Q(machine_park__icontains=q)
            | Q(capabilities_note__icontains=q) | Q(city__icontains=q)
            | Q(capabilities__name_tr__icontains=q) | Q(capabilities__name_en__icontains=q)
            | Q(certifications__code__icontains=q)
        )
    qs = qs.distinct().order_by("-is_verified", "company_name")
    page = Paginator(qs, 12).get_page(request.GET.get("page"))
    cities = (SubcontractorProfile.objects.filter(status=SubcontractorProfile.Status.APPROVED)
              .order_by("city").values_list("city", flat=True).distinct())
    params = request.GET.copy()
    params.pop("page", None)
    return render(request, "b2b/network_list.html", {
        "page": page, "capabilities": Capability.objects.filter(is_active=True),
        "certifications": Certification.objects.all(), "cities": cities,
        "countries": [(c, COUNTRIES[c]) for c in COUNTRIES], "industries": [(c, INDUSTRIES[c]) for c in INDUSTRIES],
        "f": {"cap": cap, "cert": cert, "city": city, "q": q, "country": country, "industry": industry, "verified": verified},
        "qs": params.urlencode(), "lang": lang,
    })


def opportunities(request):
    lang = get_lang(request)
    qs = Opportunity.objects.filter(is_published=True)
    show = request.GET.get("show", "")
    country = request.GET.get("country", "")
    industry = request.GET.get("industry", "")
    source = request.GET.get("source", "")
    q = request.GET.get("q", "").strip()[:100]
    if show != "all":
        qs = Opportunity.open_published()
    if country:
        qs = qs.filter(country=country)
    if industry:
        qs = qs.filter(industry=industry)
    if source in Opportunity.SourceType.values:
        qs = qs.filter(source_type=source)
    if q:
        qs = qs.filter(Q(title__icontains=q) | Q(issuer__icontains=q) | Q(summary__icontains=q))
    page = Paginator(qs, 12).get_page(request.GET.get("page"))
    params = request.GET.copy()
    params.pop("page", None)
    return render(request, "b2b/opportunities.html", {
        "page": page, "countries": [(c, COUNTRIES[c]) for c in COUNTRIES],
        "industries": [(c, INDUSTRIES[c]) for c in INDUSTRIES], "source_types": Opportunity.SourceType.choices,
        "f": {"country": country, "industry": industry, "source": source, "q": q, "show": show},
        "qs": params.urlencode(), "lang": lang, "today": timezone.localdate(),
    })


def network_detail(request, slug):
    profile = get_object_or_404(SubcontractorProfile, slug=slug, status=SubcontractorProfile.Status.APPROVED)
    docs = profile.documents.filter(verified=True)  # only staff-verified documents are listed (titles only)
    return render(request, "b2b/network_detail.html", {"p": profile, "docs": docs})


@login_required(login_url="/accounts/login/")
def profile_edit(request):
    lang = get_lang(request)
    profile = getattr(request.user, "subcontractor_profile", None)
    if request.method == "POST":
        form = SubcontractorProfileForm(request.POST, instance=profile, lang=lang)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.owner = request.user
            if profile and profile.status == SubcontractorProfile.Status.APPROVED:
                obj.status = SubcontractorProfile.Status.PENDING  # edits go through review again
                obj.is_verified = False
            obj.save()
            form.save_m2m()
            messages.success(request, "Kaydedildi, incelemeye alındı." if get_lang(request) == "tr" else "Saved, pending review.")
            return redirect("b2b:profile_edit")
    else:
        initial = {} if profile else {
            "contact_name": request.user.get_full_name() if hasattr(request.user, "get_full_name") else "",
            "contact_email": request.user.email,
        }
        form = SubcontractorProfileForm(instance=profile, initial=initial, lang=lang)
    ctx = {"form": form, "profile": profile}
    if profile:
        ctx["doc_form"] = DocumentForm(lang=lang)
        ctx["documents"] = profile.documents.all()
    return render(request, "b2b/profile_form.html", ctx)


@login_required(login_url="/accounts/login/")
@require_POST
def document_add(request):
    profile = getattr(request.user, "subcontractor_profile", None)
    if not profile:
        return redirect("b2b:profile_edit")
    form = DocumentForm(request.POST, request.FILES, lang=get_lang(request))
    if form.is_valid():
        doc = form.save(commit=False)
        doc.profile = profile
        doc.save()
        messages.success(request, "Belge yüklendi, doğrulama bekliyor." if get_lang(request) == "tr" else "Uploaded, awaiting verification.")
    else:
        messages.error(request, "; ".join(e for errs in form.errors.values() for e in errs))
    return redirect("b2b:profile_edit")


@login_required(login_url="/accounts/login/")
@require_POST
def document_delete(request, pk):
    profile = getattr(request.user, "subcontractor_profile", None)
    if profile:
        get_object_or_404(profile.documents, pk=pk).delete()
    return redirect("b2b:profile_edit")

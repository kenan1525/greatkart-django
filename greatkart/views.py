from django.db.models import Count
from django.shortcuts import render

from b2b.choices import COUNTRIES, PRIORITY_COUNTRIES
from b2b.models import Opportunity, SubcontractorProfile
from store.models import Product, Slider


def home(request):
    products = Product.objects.all().filter(anasayfa=True)
    sliders = Slider.objects.all()
    approved = SubcontractorProfile.objects.filter(status=SubcontractorProfile.Status.APPROVED)
    counts = dict(approved.values_list("country").annotate(n=Count("id")).values_list("country", "n"))
    context = {
        'products': products,
        'sliders': sliders,
        'priority_countries': [(code, COUNTRIES[code], counts.get(code, 0)) for code in PRIORITY_COUNTRIES],
        'featured_profiles': approved.prefetch_related("capabilities").order_by("-is_verified", "-updated_at")[:6],
        'open_opportunities': Opportunity.open_published()[:4],
        'profile_total': approved.count(),
    }

    return render(request, 'home.html', context)

def about(request):
    return render(request,'about.html')

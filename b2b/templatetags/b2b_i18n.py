from django import template

from ..choices import COUNTRIES, INDUSTRIES, localized

register = template.Library()


@register.simple_tag(takes_context=True)
def tr(context, turkish, english):
    """{% tr "Merhaba" "Hello" %} -> text for the active language."""
    return turkish if context.get("b2b_lang", "tr") == "tr" else english


@register.simple_tag(takes_context=True)
def cap_name(context, obj):
    """{% cap_name cap %} -> localized Capability name."""
    return obj.name(context.get("b2b_lang", "tr"))


@register.filter
def product_title(value):
    """Tidy inconsistent product names: 'kaan' -> 'Kaan', 'BAYRAKTAR' -> 'Bayraktar'.
    Mixed-case names (e.g. 'HisarO') are left as entered; fix those in admin."""
    out = []
    for w in str(value or "").split():
        if w.islower() or (w.isupper() and len(w) > 4):
            first = "İ" if w[0] == "i" else ("I" if w[0] == "ı" else w[0].upper())
            rest = w[1:].replace("I", "ı").lower() if w.isupper() else w[1:]
            w = first + rest
        out.append(w)
    return " ".join(out)


@register.simple_tag(takes_context=True)
def country_name(context, code):
    return localized(COUNTRIES, code, context.get("b2b_lang", "tr"))


@register.simple_tag(takes_context=True)
def industry_name(context, code):
    return localized(INDUSTRIES, code, context.get("b2b_lang", "tr"))

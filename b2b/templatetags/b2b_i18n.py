from django import template

register = template.Library()


@register.simple_tag(takes_context=True)
def tr(context, turkish, english):
    """{% tr "Merhaba" "Hello" %} -> text for the active language."""
    return turkish if context.get("b2b_lang", "tr") == "tr" else english


@register.simple_tag(takes_context=True)
def cap_name(context, obj):
    """{% cap_name cap %} -> localized Capability name."""
    return obj.name(context.get("b2b_lang", "tr"))

from .i18n import get_lang


def b2b_lang(request):
    return {"b2b_lang": get_lang(request)}

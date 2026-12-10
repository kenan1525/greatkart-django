"""Minimal TR/EN switch (session based). No gettext toolchain required."""
SUPPORTED = ("tr", "en")
DEFAULT = "tr"
SESSION_KEY = "b2b_lang"


def get_lang(request):
    lang = request.session.get(SESSION_KEY)
    if lang in SUPPORTED:
        return lang
    header = request.META.get("HTTP_ACCEPT_LANGUAGE", "")[:2].lower()
    return header if header in SUPPORTED else DEFAULT

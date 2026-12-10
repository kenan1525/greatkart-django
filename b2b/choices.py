"""Shared country / industry vocabularies for the international directory, RFQ targeting and the opportunity radar."""

# code -> (Turkish, English). Order = display order; priority countries first, OTHER last.
COUNTRIES = {
    "TR": ("Türkiye", "Türkiye"),
    "DE": ("Almanya", "Germany"),
    "FR": ("Fransa", "France"),
    "IT": ("İtalya", "Italy"),
    "PL": ("Polonya", "Poland"),
    "CZ": ("Çekya", "Czechia"),
    "KR": ("Güney Kore", "South Korea"),
    "GB": ("Birleşik Krallık", "United Kingdom"),
    "JP": ("Japonya", "Japan"),
    "XX": ("Diğer ülkeler", "Other countries"),
}
PRIORITY_COUNTRIES = [c for c in COUNTRIES if c != "XX"]

INDUSTRIES = {
    "aerospace": ("Havacılık ve Uzay", "Aerospace"),
    "defense_systems": ("Savunma Sistemleri", "Defense Systems"),
    "precision_cnc": ("Hassas İmalat / CNC", "Precision Manufacturing / CNC"),
    "electronics_avionics": ("Elektronik ve Aviyonik", "Electronics & Avionics"),
    "maritime_naval": ("Denizcilik ve Deniz Sistemleri", "Maritime & Naval"),
    "materials_composites": ("Malzeme ve Kompozit", "Materials & Composites"),
    "land_systems": ("Kara Sistemleri ve Araçlar", "Land Systems & Vehicles"),
    "other": ("Diğer", "Other"),
}


def _choices(mapping):
    return [(k, f"{en} / {tr}" if tr != en else en) for k, (tr, en) in mapping.items()]


COUNTRY_CHOICES = _choices(COUNTRIES)
INDUSTRY_CHOICES = _choices(INDUSTRIES)


def localized(mapping, code, lang):
    pair = mapping.get(code)
    if not pair:
        return code or ""
    return pair[0] if lang == "tr" else pair[1]

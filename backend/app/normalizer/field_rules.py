"""Rule-based field extraction and normalisation.

All functions are pure (no DB, no LLM). They handle the messy raw text that
scrapers return and produce clean typed values.

Indian real estate quirks handled:
- Prices: ₹1.5 Cr / 150 Lakhs / 1,50,00,000 / 1.5 crore
- Areas: sq.ft / sqft / sft / sq ft / sqm / sq.m
- BHK: "3 BHK" / "3BHK" / "3 Bedroom" / "Three BHK" / "3BR"
- Status: all vendor-specific phrasings → canonical enum
- Possession: "Dec 2025" / "Q4 2025" / "December, 2025" / "2026"
- Micro-market: 100+ Bengaluru locality → zone mapping
"""

from __future__ import annotations

import re
from typing import Optional

from app.models.properties import AmenityCategory, ProjectStatus, ProjectType


# ── Price ─────────────────────────────────────────────────────────────────────

_CRORE_RE = re.compile(r"([\d,]+(?:\.\d+)?)\s*(?:cr(?:ore)?s?)", re.I)
_LAKH_RE = re.compile(r"([\d,]+(?:\.\d+)?)\s*(?:l(?:akh)?s?)", re.I)
_PLAIN_RE = re.compile(r"[\d,]+(?:\.\d+)?")

_WORD_NUMBERS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
}


def normalise_price(raw: Optional[str]) -> Optional[float]:
    """Convert any Indian price notation to absolute rupees (float).

    Returns None if the string is empty or unparseable.

    >>> normalise_price("₹1.5 Cr")
    15000000.0
    >>> normalise_price("₹95 L")
    9500000.0
    >>> normalise_price("1,50,00,000")
    15000000.0
    >>> normalise_price("150 Lakhs")
    15000000.0
    """
    if not raw:
        return None
    raw = raw.strip().replace("₹", "").replace(",", "").replace("\u00a0", " ")

    m = _CRORE_RE.search(raw)
    if m:
        return float(m.group(1)) * 1_00_00_000

    m = _LAKH_RE.search(raw)
    if m:
        return float(m.group(1)) * 1_00_000

    m = _PLAIN_RE.search(raw)
    if m:
        val = float(m.group())
        # Heuristic: bare 7+ digit number is likely rupees; 2-4 digit is likely lakhs
        if val >= 10_00_000:
            return val
        if 10 <= val < 10_000:
            return val * 1_00_000  # assume lakhs
    return None


def parse_price_range(raw: Optional[str]) -> tuple[Optional[float], Optional[float]]:
    """Parse a price range string like '₹1.2 Cr - ₹1.8 Cr' or 'Starts at ₹85 L'.

    Returns (min, max). If only one value, returns (value, None).
    """
    if not raw:
        return None, None
    # Find all price-like segments
    parts = re.split(r"\s*(?:to|-|–|onwards|onward)\s*", raw, flags=re.I)
    prices = [normalise_price(p) for p in parts if normalise_price(p) is not None]
    prices = [p for p in prices if p]
    if not prices:
        return None, None
    if len(prices) == 1:
        return prices[0], None
    return min(prices), max(prices)


# ── Area ──────────────────────────────────────────────────────────────────────

_SQFT_RE = re.compile(r"([\d,]+(?:\.\d+)?)\s*(?:sq\.?\s*ft|sqft|sft|ft²|sq\.ft\.?)", re.I)
_SQM_RE = re.compile(r"([\d,]+(?:\.\d+)?)\s*(?:sq\.?\s*m(?:eter)?s?|sqm|m²)", re.I)


def normalise_area_sqft(raw: Optional[str]) -> Optional[float]:
    """Convert any area notation to square feet.

    >>> normalise_area_sqft("1,450 sq.ft")
    1450.0
    >>> normalise_area_sqft("134.7 sqm")
    1450.26
    """
    if not raw:
        return None
    raw_clean = raw.replace(",", "")

    m = _SQM_RE.search(raw_clean)
    if m:
        return round(float(m.group(1)) * 10.7639, 2)

    m = _SQFT_RE.search(raw_clean)
    if m:
        return float(m.group(1))

    # Bare number in a known area context
    m = re.search(r"([\d.]+)", raw_clean)
    if m:
        val = float(m.group(1))
        if 200 < val < 100_000:  # plausible sqft range
            return val
    return None


# ── BHK / Unit type ───────────────────────────────────────────────────────────

_BHK_RE = re.compile(
    r"(\d|one|two|three|four|five|six|seven|eight|nine|ten)"
    r"\s*(?:BHK|bhk|Bhk|BR|bed(?:room)?s?)\b",
    re.I,
)
_STUDIO_RE = re.compile(r"\bstudio\b", re.I)


def normalise_bedrooms(raw: Optional[str]) -> Optional[int]:
    """Extract bedroom count as integer.

    >>> normalise_bedrooms("3 BHK")
    3
    >>> normalise_bedrooms("Three Bedroom")
    3
    >>> normalise_bedrooms("Studio")
    0
    """
    if not raw:
        return None
    if _STUDIO_RE.search(raw):
        return 0
    m = _BHK_RE.search(raw)
    if not m:
        return None
    token = m.group(1).lower()
    return _WORD_NUMBERS.get(token, int(token) if token.isdigit() else None)


def normalise_unit_type(raw: Optional[str]) -> str:
    """Canonicalise unit type to 'XBHK' or 'Studio'.

    >>> normalise_unit_type("3 BHK + Study")
    '3BHK'
    >>> normalise_unit_type("studio apartment")
    'Studio'
    """
    if not raw:
        return "Unit"
    if _STUDIO_RE.search(raw):
        return "Studio"
    beds = normalise_bedrooms(raw)
    if beds is not None:
        return f"{beds}BHK"
    # Fallback: strip noise and return cleaned
    cleaned = re.sub(r"[^A-Za-z0-9 ]", "", raw).strip()
    return cleaned[:20] if cleaned else "Unit"


# ── Project status ────────────────────────────────────────────────────────────

_STATUS_MAP: list[tuple[list[str], ProjectStatus]] = [
    (
        ["pre.launch", "pre launch", "upcoming", "new launch", "coming soon", "announced"],
        ProjectStatus.pre_launch,
    ),
    (
        ["under construction", "ongoing", "under_construction", "construction"],
        ProjectStatus.under_construction,
    ),
    (
        ["ready to move", "ready to occupy", "possession", "completed", "launched"],
        ProjectStatus.ready_to_move,
    ),
    (
        ["sold out", "completed project"],
        ProjectStatus.completed,
    ),
]


def normalise_project_status(raw: Optional[str]) -> ProjectStatus:
    """Map raw status string to canonical ProjectStatus enum.

    Defaults to under_construction when the string is ambiguous.
    """
    if not raw:
        return ProjectStatus.under_construction
    raw_lower = raw.lower()
    for keywords, status in _STATUS_MAP:
        if any(kw in raw_lower for kw in keywords):
            return status
    return ProjectStatus.under_construction


# ── Project type ──────────────────────────────────────────────────────────────

_TYPE_SIGNALS: list[tuple[list[str], ProjectType]] = [
    (["villa", "independent house", "row house", "bungalow", "townhouse"], ProjectType.villa),
    (["plot", "plotted", "land", "site"], ProjectType.plot),
    (["high rise", "highrise", "sky", "tower", "luxury high"], ProjectType.high_rise),
]


def normalise_project_type(
    name: Optional[str] = None,
    description: Optional[str] = None,
    status_raw: Optional[str] = None,
) -> ProjectType:
    """Infer project type from available text signals."""
    text = " ".join(filter(None, [name, description, status_raw])).lower()
    for signals, ptype in _TYPE_SIGNALS:
        if any(s in text for s in signals):
            return ptype
    return ProjectType.apartment


# ── Possession date ────────────────────────────────────────────────────────────

_MONTH_MAP = {
    "jan": "Jan", "feb": "Feb", "mar": "Mar", "apr": "Apr",
    "may": "May", "jun": "Jun", "jul": "Jul", "aug": "Aug",
    "sep": "Sep", "oct": "Oct", "nov": "Nov", "dec": "Dec",
    "january": "Jan", "february": "Feb", "march": "Mar", "april": "Apr",
    "june": "Jun", "july": "Jul", "august": "Aug", "september": "Sep",
    "october": "Oct", "november": "Nov", "december": "Dec",
}
_QUARTER_RE = re.compile(r"Q([1-4])\s*[,/-]?\s*(20\d{2})", re.I)
_MON_YEAR_RE = re.compile(
    r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec|"
    r"january|february|march|april|june|july|august|september|october|november|december)"
    r"[,. ]+?(20\d{2})",
    re.I,
)
_YEAR_RE = re.compile(r"\b(20[2-9]\d)\b")


def normalise_possession_date(raw: Optional[str]) -> Optional[str]:
    """Normalise possession date to a short readable string.

    Examples:
        "December, 2025"         → "Dec 2025"
        "Q4 2025"                → "Q4 2025"
        "2026"                   → "2026"
        "Ready to Move"          → "Ready"
        "Possession by Dec 2025" → "Dec 2025"
    """
    if not raw:
        return None
    raw = raw.strip()

    if re.search(r"ready|move.?in|immediate", raw, re.I):
        return "Ready"

    m = _QUARTER_RE.search(raw)
    if m:
        return f"Q{m.group(1)} {m.group(2)}"

    m = _MON_YEAR_RE.search(raw)
    if m:
        month = _MONTH_MAP.get(m.group(1).lower(), m.group(1))
        return f"{month} {m.group(2)}"

    m = _YEAR_RE.search(raw)
    if m:
        return m.group(1)

    return raw[:30] if raw else None


# ── RERA ──────────────────────────────────────────────────────────────────────

# Karnataka RERA format: PRM/KA/RERA/1251/446/PR/210427/003947
_RERA_KA_RE = re.compile(r"PRM/KA/RERA/[\d/]+[A-Z]*/?[\d]+", re.I)
# Generic RERA: TN/01/Building/0001/2023 etc.
_RERA_GEN_RE = re.compile(r"[A-Z]{2}/\d+/[A-Za-z]+/\d+/\d{4}", re.I)
# Short form: PR followed by digits
_RERA_SHORT_RE = re.compile(r"\bPR\d{5,}\b", re.I)


def normalise_rera(raw: Optional[str]) -> Optional[str]:
    """Extract a valid RERA registration number from raw text."""
    if not raw:
        return None
    for pattern in (_RERA_KA_RE, _RERA_GEN_RE, _RERA_SHORT_RE):
        m = pattern.search(raw)
        if m:
            return m.group(0).upper()
    # Return as-is if it looks short and registration-like
    cleaned = raw.strip()
    if 5 < len(cleaned) < 60 and not cleaned.lower().startswith("rera"):
        return cleaned
    return None


# ── Amenity categorisation ────────────────────────────────────────────────────

_AMENITY_CATEGORIES: list[tuple[list[str], AmenityCategory]] = [
    (
        ["swimming pool", "pool", "gym", "clubhouse", "club house", "spa", "jacuzzi",
         "tennis court", "badminton court", "basketball court", "squash court",
         "amphitheatre", "amphitheater", "indoor games", "outdoor games",
         "cricket net", "jogging track", "cycling track", "yoga deck",
         "meditation", "party hall", "banquet", "library", "reading room",
         "mini theatre", "home theatre", "multiplex"],
        AmenityCategory.lifestyle,
    ),
    (
        ["cctv", "24/7 security", "gated community", "intercom", "video doorbell",
         "security cabin", "boom barrier", "access control", "fire safety",
         "fire alarm", "sprinkler", "emergency", "panic button"],
        AmenityCategory.security,
    ),
    (
        ["solar panel", "rainwater harvesting", "sewage treatment", "organic waste",
         "ev charging", "electric vehicle", "green building", "leed", "igbc",
         "energy efficient", "rooftop garden", "sky garden", "terrace garden"],
        AmenityCategory.sustainability,
    ),
    (
        ["metro", "bus stop", "highway", "expressway", "airport", "railway",
         "flyover", "road widening", "smart city", "wifi", "fiber internet",
         "high speed internet", "co-working"],
        AmenityCategory.connectivity,
    ),
    (
        ["lift", "elevator", "power backup", "water supply", "sewage", "parking",
         "visitor parking", "basement parking", "garbage chute", "common area",
         "maintenance", "society"],
        AmenityCategory.basic,
    ),
]


def categorise_amenity(name: str) -> AmenityCategory:
    """Return the best-fit category for a given amenity name."""
    name_lower = name.lower()
    for keywords, category in _AMENITY_CATEGORIES:
        if any(kw in name_lower for kw in keywords):
            return category
    return AmenityCategory.basic  # default


def normalise_amenities(raw_list: list[str]) -> list[tuple[str, AmenityCategory]]:
    """Normalise a list of raw amenity strings.

    Returns list of (cleaned_name, category) tuples. Deduplicates.
    """
    seen: set[str] = set()
    result: list[tuple[str, AmenityCategory]] = []
    for raw in raw_list:
        cleaned = raw.strip().title()
        if not cleaned or len(cleaned) < 3 or len(cleaned) > 100:
            continue
        key = cleaned.lower()
        if key in seen:
            continue
        seen.add(key)
        result.append((cleaned, categorise_amenity(cleaned)))
    return result


# ── Micro-market mapping ──────────────────────────────────────────────────────

# Full Bengaluru locality → micro-market zone mapping
_BENGALURU_MICRO_MARKETS: dict[str, str] = {
    # East
    "whitefield": "East Bengaluru", "sarjapur": "East Bengaluru",
    "varthur": "East Bengaluru", "mahadevapura": "East Bengaluru",
    "marathahalli": "East Bengaluru", "kundalahalli": "East Bengaluru",
    "kadugodi": "East Bengaluru", "hopefarm": "East Bengaluru",
    "itpl": "East Bengaluru", "brookefield": "East Bengaluru",
    "k r puram": "East Bengaluru", "krishnarajapuram": "East Bengaluru",
    "panathur": "East Bengaluru", "doddanekundi": "East Bengaluru",
    "spice garden": "East Bengaluru",
    # South
    "koramangala": "South Bengaluru", "hsr layout": "South Bengaluru",
    "btm layout": "South Bengaluru", "btm": "South Bengaluru",
    "jp nagar": "South Bengaluru", "jayanagar": "South Bengaluru",
    "bannerghatta": "South Bengaluru", "electronic city": "South Bengaluru",
    "kanakapura": "South Bengaluru", "banashankari": "South Bengaluru",
    "hulimavu": "South Bengaluru", "gottigere": "South Bengaluru",
    "begur": "South Bengaluru", "hongasandra": "South Bengaluru",
    "uttarahalli": "South Bengaluru", "arekere": "South Bengaluru",
    "bommanahalli": "South Bengaluru", "haralur": "South Bengaluru",
    "haraluru": "South Bengaluru", "carmelaram": "South Bengaluru",
    "bellandur": "South Bengaluru", "iblur": "South Bengaluru",
    # North
    "hebbal": "North Bengaluru", "yelahanka": "North Bengaluru",
    "devanahalli": "North Bengaluru", "thanisandra": "North Bengaluru",
    "bagalur": "North Bengaluru", "kogilu": "North Bengaluru",
    "jakkur": "North Bengaluru", "sahakara nagar": "North Bengaluru",
    "banaswadi": "North Bengaluru", "rt nagar": "North Bengaluru",
    "vidyaranyapura": "North Bengaluru", "bhattarahalli": "North Bengaluru",
    "budigere": "North Bengaluru", "nandi hills": "North Bengaluru",
    "aerospace park": "North Bengaluru",
    # West
    "rajajinagar": "West Bengaluru", "malleshwaram": "West Bengaluru",
    "basaveshwara nagar": "West Bengaluru", "vijayanagar": "West Bengaluru",
    "magadi road": "West Bengaluru", "tumkur road": "West Bengaluru",
    "jalahalli": "West Bengaluru", "peenya": "West Bengaluru",
    # Central
    "indiranagar": "Central Bengaluru", "ulsoor": "Central Bengaluru",
    "mg road": "Central Bengaluru", "richmond town": "Central Bengaluru",
    "lavelle road": "Central Bengaluru", "cunningham road": "Central Bengaluru",
    "domlur": "Central Bengaluru", "langford town": "Central Bengaluru",
    "shanthala nagar": "Central Bengaluru", "sadashivanagar": "Central Bengaluru",
    "vasanth nagar": "Central Bengaluru",
}


def infer_micro_market(locality: Optional[str], city: str = "Bengaluru") -> Optional[str]:
    """Map a locality string to a micro-market zone name."""
    if not locality:
        return None
    loc_lower = locality.lower()
    for key, zone in _BENGALURU_MICRO_MARKETS.items():
        if key in loc_lower:
            return zone
    return city


# ── Slug ──────────────────────────────────────────────────────────────────────

def make_slug(name: str) -> str:
    """Generate a URL-safe slug from a project name."""
    slug = re.sub(r"[^\w\s-]", "", name.lower())
    slug = re.sub(r"[\s_]+", "-", slug).strip("-")
    return slug[:200]

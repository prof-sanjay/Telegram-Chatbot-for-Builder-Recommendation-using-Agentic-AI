"""Intent classification and query filter extraction.

Two-stage approach:
1. Fast keyword rules — covers 90% of queries with zero latency
2. LLM fallback — for ambiguous queries (only fires if rules are inconclusive)

Intent taxonomy:
  comparison  - compare named projects head-to-head
  search      - find properties by criteria (BHK / budget / location)
  market      - market trends, micro-market scores, investment advice
  direct      - conversational / general questions
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Optional

import structlog

from app.models.properties import ProjectStatus, ProjectType

log = structlog.get_logger(__name__)

# ── Search filters dataclass ───────────────────────────────────────────────────

@dataclass
class SearchFilters:
    bedrooms: Optional[list[int]] = None
    price_max: Optional[float] = None
    price_min: Optional[float] = None
    locality: Optional[str] = None
    micro_market: Optional[str] = None
    builder_slugs: Optional[list[str]] = None
    status: Optional[ProjectStatus] = None
    project_type: Optional[ProjectType] = None

    def is_empty(self) -> bool:
        return not any([
            self.bedrooms, self.price_max, self.price_min,
            self.locality, self.micro_market, self.builder_slugs,
        ])


@dataclass
class IntentResult:
    intent: str                                    # comparison | search | market | direct
    project_names: list[str] = field(default_factory=list)
    filters: SearchFilters = field(default_factory=SearchFilters)
    via_llm: bool = False


# ── Builder name → slug mapping ───────────────────────────────────────────────

_BUILDER_ALIASES: dict[str, list[str]] = {
    "brigade": ["brigade"],
    "prestige": ["prestige"],
    "sobha": ["sobha"],
    "confident": ["confident"],
    "provident": ["provident"],
}

_COMPARISON_KEYWORDS = re.compile(
    r"\bcompare\b|"
    r"\bvs\.?\b|"
    r"\bversus\b|"
    r"\bdifference between\b|"
    r"\bbetter\b.*\bor\b|"
    r"\bwhich is better\b",
    re.I,
)

_MARKET_KEYWORDS = re.compile(
    r"\btrend(ing)?\b|"
    r"\bmicro.?market\b|"
    r"\binvestment\b|"
    r"\bappreciation\b|"
    r"\bprice.?growth\b|"
    r"\bhot.?spot\b|"
    r"\bbest area\b|"
    r"\bbest.?location\b|"
    r"\bmarket.?(report|data|score|intel)\b|"
    r"\binfrastructure\b",
    re.I,
)

_SEARCH_KEYWORDS = re.compile(
    r"\bshow\s+me\b|"
    r"\bfind\b|"
    r"\blooking\s+for\b|"
    r"\bsearch\b|"
    r"\bneed\s+a\b|"
    r"\bwant\s+a\b|"
    r"\bavailable\b|"
    r"\bunder\b.*(?:cr|lakh)|"
    r"\d\s*BHK|"
    r"\bbudget\b",
    re.I,
)

# Patterns for extracting project names from comparison queries
# Matches: "compare X vs Y", "X or Y", "X versus Y"
_VS_SPLITTER = re.compile(
    r"\bcompare\s+|"
    r"\s+vs\.?\s+|"
    r"\s+versus\s+|"
    r"\s+or\s+",
    re.I,
)

# Patterns for location extraction from search queries
_LOCATION_EXTRACT = re.compile(
    r"\bin\s+([A-Z][A-Za-z ]{3,30}?)(?:\s*,|\s+under|\s+below|\s+near|\s+with|\s*$)",
    re.I,
)
_NEAR_EXTRACT = re.compile(
    r"\bnear\s+([A-Z][A-Za-z ]{3,30})(?:\s|$)",
    re.I,
)


# ── Price extraction ──────────────────────────────────────────────────────────

_PRICE_UNDER = re.compile(
    r"(?:under|below|less\s+than|within|upto?|up\s+to)"
    r"\s+₹?\s*([\d.]+)\s*(cr(?:ore)?s?|l(?:akh)?s?)\b",
    re.I,
)
_PRICE_ABOVE = re.compile(
    r"(?:above|more\s+than|over|atleast|at\s+least)"
    r"\s+₹?\s*([\d.]+)\s*(cr(?:ore)?s?|l(?:akh)?s?)\b",
    re.I,
)
_BHK_EXTRACT = re.compile(r"(\d)\s*BHK", re.I)
_WORD_BHK = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5}


def _parse_amount(val: str, unit: str) -> float:
    v = float(val)
    u = unit.lower()
    if u.startswith("c"):
        return v * 1_00_00_000
    return v * 1_00_000


# ── Public API ─────────────────────────────────────────────────────────────────

def classify_and_extract(query: str) -> IntentResult:
    """Classify intent and extract filters using keyword rules.

    Never raises — always returns a valid IntentResult.
    """
    # ── Comparison check ──────────────────────────────────────────────────────
    if _COMPARISON_KEYWORDS.search(query):
        names = _extract_project_names(query)
        return IntentResult(intent="comparison", project_names=names)

    # ── Market check ──────────────────────────────────────────────────────────
    if _MARKET_KEYWORDS.search(query):
        return IntentResult(intent="market")

    # ── Search check ──────────────────────────────────────────────────────────
    filters = _extract_filters_rules(query)
    if _SEARCH_KEYWORDS.search(query) or not filters.is_empty():
        return IntentResult(intent="search", filters=filters)

    # Default: treat as conversational
    return IntentResult(intent="direct")


async def classify_and_extract_with_llm(query: str) -> IntentResult:
    """Full classification including LLM fallback for ambiguous queries."""
    result = classify_and_extract(query)

    # Only call LLM if intent is 'direct' with a non-trivial query
    # (user might be asking a search without explicit keywords)
    if result.intent == "direct" and len(query.split()) > 4:
        llm_result = await _llm_classify(query)
        if llm_result:
            result = llm_result
            result.via_llm = True

    # For search intent with empty filters, try LLM filter extraction
    if result.intent == "search" and result.filters.is_empty():
        llm_filters = await _llm_extract_filters(query)
        if llm_filters:
            result.filters = llm_filters

    return result


# ── Private helpers ────────────────────────────────────────────────────────────

def _extract_project_names(query: str) -> list[str]:
    """Extract project names from a comparison query."""
    # Remove leading "compare" keyword
    clean = re.sub(r"^compare\s+", "", query.strip(), flags=re.I)
    # Split on vs/versus/or
    parts = _VS_SPLITTER.split(clean)
    names = []
    for part in parts:
        part = part.strip().strip("?.,")
        # Keep only parts that look like project names (not generic words)
        if len(part) > 4 and not re.match(r"^(what|which|is|the|a|an|better|good|between)\b", part, re.I):
            names.append(part.title())
    return names[:4]  # cap at 4


def _extract_filters_rules(query: str) -> SearchFilters:
    """Regex-based filter extraction — fast, no API calls."""
    filters = SearchFilters()

    # Price max (under/below X)
    m = _PRICE_UNDER.search(query)
    if m:
        filters.price_max = _parse_amount(m.group(1), m.group(2))

    # Price min (above/over X)
    m = _PRICE_ABOVE.search(query)
    if m:
        filters.price_min = _parse_amount(m.group(1), m.group(2))

    # BHK (digits)
    bhk_matches = _BHK_EXTRACT.findall(query)
    if bhk_matches:
        filters.bedrooms = list({int(b) for b in bhk_matches})

    # BHK (words)
    for word, count in _WORD_BHK.items():
        if re.search(rf"\b{word}\s+(?:bhk|bedroom)", query, re.I):
            if filters.bedrooms is None:
                filters.bedrooms = []
            if count not in filters.bedrooms:
                filters.bedrooms.append(count)

    # Location
    m = _LOCATION_EXTRACT.search(query) or _NEAR_EXTRACT.search(query)
    if m:
        filters.locality = m.group(1).strip()

    # Builder
    builder_slugs: list[str] = []
    for slug, aliases in _BUILDER_ALIASES.items():
        if any(re.search(rf"\b{a}\b", query, re.I) for a in aliases):
            builder_slugs.append(slug)
    if builder_slugs:
        filters.builder_slugs = builder_slugs

    # Status signals
    if re.search(r"ready\s+to\s+move|ready\s+possession|immediate\s+possession", query, re.I):
        filters.status = ProjectStatus.ready_to_move
    elif re.search(r"under\s+construction|ongoing", query, re.I):
        filters.status = ProjectStatus.under_construction
    elif re.search(r"pre.?launch|upcoming|new\s+launch", query, re.I):
        filters.status = ProjectStatus.pre_launch

    # Project type
    if re.search(r"\bvilla\b", query, re.I):
        filters.project_type = ProjectType.villa
    elif re.search(r"\bplot\b|\bplotted\b", query, re.I):
        filters.project_type = ProjectType.plot

    return filters


async def _llm_classify(query: str) -> Optional[IntentResult]:
    """Use fast model via OpenRouter to classify intent when rules are inconclusive."""
    from app.agent.prompts import INTENT_CLASSIFICATION_PROMPT
    from app.config import get_settings
    settings = get_settings()
    if not settings.openrouter_api_key:
        return None
    try:
        from openai import AsyncOpenAI
        client = AsyncOpenAI(
            api_key=settings.openrouter_api_key,
            base_url=settings.openrouter_base_url,
        )
        response = await client.chat.completions.create(
            model=settings.llm_fast_model,
            max_tokens=200,
            messages=[{"role": "user", "content": INTENT_CLASSIFICATION_PROMPT.format(query=query)}],
        )
        raw = response.choices[0].message.content or ""
        raw = raw.strip()
        raw = re.sub(r"^```(?:json)?\s*", "", raw)
        raw = re.sub(r"\s*```$", "", raw)
        data = json.loads(raw)
        intent = data.get("intent", "direct")
        names = data.get("project_names", [])
        filters = SearchFilters()
        return IntentResult(intent=intent, project_names=names, filters=filters)
    except Exception as exc:
        log.debug("intent.llm_failed", error=str(exc))
        return None


async def _llm_extract_filters(query: str) -> Optional[SearchFilters]:
    """Use fast model via OpenRouter to extract filters from complex queries."""
    from app.agent.prompts import FILTER_EXTRACTION_PROMPT
    from app.config import get_settings
    settings = get_settings()
    if not settings.openrouter_api_key:
        return None
    try:
        from openai import AsyncOpenAI
        client = AsyncOpenAI(
            api_key=settings.openrouter_api_key,
            base_url=settings.openrouter_base_url,
        )
        response = await client.chat.completions.create(
            model=settings.llm_fast_model,
            max_tokens=300,
            messages=[{"role": "user", "content": FILTER_EXTRACTION_PROMPT.format(query=query)}],
        )
        raw = response.choices[0].message.content or ""
        raw = raw.strip()
        raw = re.sub(r"^```(?:json)?\s*", "", raw)
        raw = re.sub(r"\s*```$", "", raw)
        data = json.loads(raw)
        filters = SearchFilters()
        if data.get("bedrooms"):
            filters.bedrooms = [int(b) for b in data["bedrooms"]]
        if data.get("price_max"):
            filters.price_max = float(data["price_max"])
        if data.get("price_min"):
            filters.price_min = float(data["price_min"])
        filters.locality = data.get("locality")
        filters.micro_market = data.get("micro_market")
        if data.get("builder_slugs"):
            filters.builder_slugs = data["builder_slugs"]
        return filters
    except Exception as exc:
        log.debug("intent.llm_filter_failed", error=str(exc))
        return None

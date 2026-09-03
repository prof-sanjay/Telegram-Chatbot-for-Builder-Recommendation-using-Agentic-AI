"""LLM enrichment for missing project fields.

Called only when rule-based extraction leaves critical fields empty.
Uses Claude Haiku (cheapest/fastest) to infer missing data from available
scraped content. Never hallucinate — the prompt enforces null for unknowns.

Fields this enricher can fill:
  - locality, micro_market     (from description / project name)
  - possession_date            (from unstructured date text)
  - project_type               (apartment / villa / plot / high_rise)
  - description                (brief summary from available data)
  - total_units                (extracted from description text)
"""

from __future__ import annotations

import json
import re
from typing import Any, Optional

import structlog
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from app.config import get_settings
from app.scrapers.base import ProjectDetails

log = structlog.get_logger(__name__)

# ── Prompt template ───────────────────────────────────────────────────────────

_SYSTEM_PROMPT = """\
You are a real estate data extraction assistant specialising in Indian real estate,
particularly in Bengaluru. Your task is to extract missing structured fields from
raw scraped web content about a residential project.

Rules:
1. Extract only information explicitly present in the provided text.
2. If a field cannot be determined from the text, return null — never guess.
3. Return valid JSON only. No markdown, no code blocks, no explanations.
4. For micro_market, use one of: East Bengaluru, South Bengaluru, North Bengaluru,
   West Bengaluru, Central Bengaluru — only if the locality clearly maps to one.
5. For project_type, use exactly: apartment / villa / plot / high_rise.
6. For possession_date, normalise to: "Mon YYYY", "Q1 YYYY", "YYYY", or "Ready".
"""

_USER_TEMPLATE = """\
Project name: {name}
Builder: {builder}
City: {city}
Raw locality text: {locality}
Raw status text: {status}
Raw description: {description}
Raw price text: {price}
Raw configurations: {configs}

Fields to extract (return null if unknown):
{fields_json}

Return only a JSON object with the keys listed above.
"""


# ── Enricher ──────────────────────────────────────────────────────────────────

async def enrich_missing_fields(
    details: ProjectDetails,
    missing_fields: list[str],
) -> dict[str, Any]:
    """Ask LLM (via OpenRouter) to fill in the given missing_fields from ProjectDetails context.

    Returns a dict with the requested fields (value or null).
    Raises no exceptions — logs errors and returns empty dict on failure.
    """
    settings = get_settings()
    if not settings.openrouter_api_key:
        log.debug("enricher.no_api_key_skipping")
        return {}

    if not missing_fields:
        return {}

    try:
        return await _call_llm(details, missing_fields, settings)
    except Exception as exc:
        log.warning("enricher.failed", project=details.name, error=str(exc))
        return {}


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=2, max=10),
    retry=retry_if_exception_type(Exception),
    reraise=False,
)
async def _call_llm(
    details: ProjectDetails,
    missing_fields: list[str],
    settings,
) -> dict[str, Any]:
    """Make the actual OpenRouter API call with retry logic."""
    from openai import AsyncOpenAI

    fields_schema = {f: None for f in missing_fields}
    user_msg = _USER_TEMPLATE.format(
        name=details.name,
        builder=details.builder_slug,
        city=details.city or "Bengaluru",
        locality=details.locality or "",
        status=details.status_raw or "",
        description=(details.description or "")[:800],
        price=f"{details.price_min_raw or ''} – {details.price_max_raw or ''}".strip(" –"),
        configs=", ".join(details.configurations_raw or []),
        fields_json=json.dumps(fields_schema, indent=2),
    )

    client = AsyncOpenAI(
        api_key=settings.openrouter_api_key,
        base_url=settings.openrouter_base_url,
    )
    response = await client.chat.completions.create(
        model=settings.llm_fast_model,
        max_tokens=400,
        messages=[
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": user_msg},
        ],
    )

    raw_text = (response.choices[0].message.content or "").strip()

    # Strip markdown code fences if present
    raw_text = re.sub(r"^```(?:json)?\s*", "", raw_text)
    raw_text = re.sub(r"\s*```$", "", raw_text)

    parsed = json.loads(raw_text)
    log.info(
        "enricher.success",
        project=details.name,
        filled={k: v for k, v in parsed.items() if v is not None},
    )
    return parsed


# ── Field selection logic ─────────────────────────────────────────────────────

def select_missing_fields(details: ProjectDetails) -> list[str]:
    """Determine which fields are worth asking the LLM about.

    Only request fields that are:
    1. Missing (None / empty) in the scraped data.
    2. Inferable from the available description / project name.
    """
    missing: list[str] = []

    if not details.locality:
        missing.append("locality")
    if not details.city:
        missing.append("city")
    if details.locality and not _has_micro_market(details.locality):
        missing.append("micro_market")
    if not details.possession_date_raw:
        missing.append("possession_date")
    if not details.description and (details.price_min_raw or details.configurations_raw):
        missing.append("description")
    if not details.total_units_raw:
        missing.append("total_units")

    # Only enrich if there's enough source text to work with
    has_content = any([
        details.description,
        details.locality,
        details.configurations_raw,
        details.price_min_raw,
    ])
    return missing if has_content else []


def _has_micro_market(locality: str) -> bool:
    """Quick check: does the locality already map to a known zone?"""
    from app.normalizer.field_rules import infer_micro_market
    zone = infer_micro_market(locality)
    return zone not in (None, "Bengaluru")

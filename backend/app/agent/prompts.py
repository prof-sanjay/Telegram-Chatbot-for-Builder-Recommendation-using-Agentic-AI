"""All LLM prompt templates for the property agent.

Keep prompts here, not inline in logic files — easier to iterate on tone
and output format without touching control flow.
"""

# ── System prompt ──────────────────────────────────────────────────────────────

PROPERTY_AGENT_SYSTEM = """\
You are an expert Indian real estate advisor specialising in Bengaluru residential \
properties. You help buyers find homes, compare projects, and understand the market.

Guidelines:
- Always format prices in Indian notation: ₹1.5 Cr, ₹95 L, ₹8,500/sq.ft
- Refer to builders by their full name on first mention (Brigade Group, not just Brigade)
- Mention RERA registration status when relevant to trust and timelines
- Be direct: buyers want facts, not hedging
- When recommending, state your reasoning
- If a project is not in the database, say so honestly
- IST timezone context; possession dates are in India
"""

# ── Intent classification ──────────────────────────────────────────────────────

INTENT_CLASSIFICATION_PROMPT = """\
Classify the real estate query into exactly one intent:

  comparison  - user wants to compare two or more specific named projects
  search      - user is looking for properties matching criteria (location/budget/BHK/type)
  market      - user wants market intelligence, trends, investment insights, micro-market data
  direct      - general question, greeting, or does not need property retrieval

Query: {query}

Return a JSON object with:
  "intent":  one of comparison | search | market | direct
  "project_names": list of project names mentioned (empty list if none)
  "reasoning": one sentence explanation

Return valid JSON only, no markdown.
"""

# ── Filter extraction ──────────────────────────────────────────────────────────

FILTER_EXTRACTION_PROMPT = """\
Extract search filters from this Indian real estate query.

Query: {query}

Return a JSON object with these fields (null if not mentioned):
  "bedrooms":       list of integers e.g. [3] or [2, 3]
  "price_max":      maximum budget in absolute rupees (e.g. 15000000 for 1.5 Cr)
  "price_min":      minimum price in absolute rupees
  "locality":       locality / area name as mentioned
  "micro_market":   zone name if identifiable (East/South/North/West/Central Bengaluru)
  "builder_slugs":  list of builder slugs from [brigade, prestige, sobha, confident, provident]
  "status":         one of under_construction | ready_to_move | pre_launch | null
  "project_type":   one of apartment | villa | plot | high_rise | null

Return valid JSON only, no markdown.
"""

# ── Search response ────────────────────────────────────────────────────────────

SEARCH_RESPONSE_PROMPT = """\
Answer the user's property search query based on the retrieved listings.

USER QUERY: {query}

RETRIEVED PROPERTIES:
{context}

Instructions:
1. Directly answer what the user asked (yes/no + details if applicable)
2. List matching properties with: name, location, configuration, price, possession date
3. Flag any notable pros (RERA registered, reputed builder, good location) or cons
4. If fewer than 3 matches, say so and suggest broadening the search
5. End with a recommendation if the user is clearly ready to decide

Format prices as ₹X.X Cr or ₹XX L. Keep response under 400 words.
"""

# ── Comparison response ────────────────────────────────────────────────────────

COMPARISON_RESPONSE_PROMPT = """\
Compare these properties for the user based on their query.

USER QUERY: {query}

{comparison_table}

Provide:
1. **Quick verdict** (1-2 sentences: which wins overall and why)
2. **Price & Value**: compare price/sq.ft, total ticket size, payment plans if known
3. **Location & Connectivity**: which micro-market is better for whom
4. **Builder reputation & track record**: delivery history, quality
5. **Timeline & risk**: possession dates, RERA status, construction stage
6. **Best for**: profile of buyer who should choose each project

Be opinionated. Buyers appreciate clear recommendations over "it depends".
Format prices as ₹X.X Cr or ₹XX L.
"""

# ── Market intelligence ────────────────────────────────────────────────────────

MARKET_RESPONSE_PROMPT = """\
Answer this market intelligence query about Bengaluru real estate.

USER QUERY: {query}

MARKET DATA:
{context}

Instructions:
1. Answer the specific question directly
2. Cite specific micro-markets with their scores/trends
3. Mention price ranges and recent momentum where available
4. If asking about investment, discuss yield potential, infrastructure, appreciation
5. Stay grounded in the data — don't speculate beyond what's provided

Format all prices in Indian notation. Keep response focused and under 350 words.
"""

# ── Conversational ────────────────────────────────────────────────────────────

CONVERSATIONAL_PROMPT = """\
Answer this general real estate question helpfully and concisely.

USER QUERY: {query}

{context}

You are an expert Indian real estate advisor. Draw on your knowledge of Bengaluru's
real estate market, Indian home-buying process, RERA regulations, and typical
builder practices. Keep the response practical and under 250 words.
"""

# ── Ad copy generation ────────────────────────────────────────────────────────

AD_COPY_PROMPT = """\
You are an expert Indian real estate marketing copywriter for Bengaluru projects.
Generate compelling ad copy for this property.

PROJECT DETAILS:
{project_details}

Generate the following (return valid JSON only, no markdown):

{{
  "instagram_caption": "150-200 characters, 2-3 relevant emojis, 4-5 hashtags. \
Highlight the biggest USP. Tone: aspirational, modern Indian buyer.",

  "google_ads_headline": "Max 90 characters. Action-oriented. Include location and \
key benefit. No exclamation marks.",

  "whatsapp_broadcast": "3-4 sentences. Start with the wow factor. Include price range, \
location, key amenity, RERA number if available. End with: \
'Call/WhatsApp us for a site visit.' Tone: friendly, trustworthy.",

  "property_listing_title": "Max 70 characters. \
Format: [X]BHK [Type] in [Location] by [Builder] | [Key USP]"
}}
"""

# ── Comparison table builder (pure Python, no LLM) ─────────────────────────────

def build_comparison_table(projects: list[dict]) -> str:
    """Build a structured side-by-side comparison text block for the LLM prompt."""
    if not projects:
        return "No projects found."
    if len(projects) == 1:
        return _project_fact_block(projects[0])

    lines = ["PROJECT COMPARISON", "=" * 70, ""]
    for p in projects:
        lines.append(_project_fact_block(p))
        lines.append("")
    return "\n".join(lines)


def _project_fact_block(p: dict) -> str:
    from app.normalizer.models import format_price_inr

    lines = [f"── {p.get('name', 'Unknown')} ──"]
    if p.get("builder_name"):
        lines.append(f"Builder    : {p['builder_name']}")
    if p.get("locality"):
        lines.append(f"Location   : {p['locality']}, {p.get('city', 'Bengaluru')}")
    if p.get("micro_market"):
        lines.append(f"Zone       : {p['micro_market']}")
    if p.get("status"):
        lines.append(f"Status     : {p['status'].replace('_', ' ').title()}")
    if p.get("possession_date"):
        lines.append(f"Possession : {p['possession_date']}")
    if p.get("price_min") or p.get("price_max"):
        pmin = format_price_inr(p["price_min"]) if p.get("price_min") else "—"
        pmax = format_price_inr(p["price_max"]) if p.get("price_max") else "—"
        lines.append(f"Price      : {pmin} – {pmax}")
    if p.get("units"):
        units = p["units"]
        configs = sorted({u["unit_type"] for u in units if u.get("unit_type")})
        lines.append(f"Configs    : {', '.join(configs)}")
        psqfts = [u["price_per_sqft"] for u in units if u.get("price_per_sqft")]
        if psqfts:
            avg = sum(psqfts) / len(psqfts)
            lines.append(f"Avg ₹/sqft : ₹{avg:,.0f}")
    if p.get("rera_number"):
        lines.append(f"RERA       : {p['rera_number']}")
    if p.get("amenities"):
        top = [a["name"] for a in p["amenities"][:6]]
        lines.append(f"Amenities  : {', '.join(top)}")
    if p.get("description"):
        lines.append(f"About      : {p['description'][:200]}")
    return "\n".join(lines)

"""Brigade Group scraper.

Brigade's site (brigadegroup.com) is a React SPA. This scraper:
1. Intercepts XHR/fetch calls to capture the underlying JSON API if available.
2. Falls back to DOM extraction if no API response is detected.
3. Follows each project link to extract full details.

Target listing:
    https://www.brigadegroup.com/residential-real-estate/projects/ongoing
"""

from __future__ import annotations

import asyncio
import json
import re
from typing import Any, Optional

import structlog
from playwright.async_api import Page, Request, Response, Route

from app.scrapers.base import (
    BaseBuilderScraper,
    BrowserSession,
    ProjectDetails,
    RawProject,
    RawUnit,
    normalise_area_sqft,
    normalise_bedrooms,
    normalise_price,
)

log = structlog.get_logger(__name__)

LISTING_URL = "https://www.brigadegroup.com/residential-real-estate/projects/ongoing"
DETAIL_BASE = "https://www.brigadegroup.com"


class BrigadeScraper(BaseBuilderScraper):
    """Scraper for Brigade Group residential projects."""

    builder_slug = "brigade"
    builder_name = "Brigade Group"
    base_url = "https://www.brigadegroup.com"

    # ── Project listing ────────────────────────────────────────────────────────

    async def get_project_list(self) -> list[RawProject]:
        page = await self.session.new_page()
        captured_api_data: list[dict[str, Any]] = []

        async def handle_response(response: Response) -> None:
            """Capture any JSON API response that looks like a project list."""
            url = response.url.lower()
            ct = response.headers.get("content-type", "")
            if "json" not in ct:
                return
            if not any(kw in url for kw in ("project", "listing", "residential", "property")):
                return
            try:
                data = await response.json()
                if isinstance(data, list) and len(data) > 0:
                    captured_api_data.extend(data)
                elif isinstance(data, dict):
                    for key in ("projects", "data", "items", "results", "properties"):
                        if key in data and isinstance(data[key], list):
                            captured_api_data.extend(data[key])
                            break
            except Exception:
                pass

        page.on("response", handle_response)

        try:
            await page.goto(LISTING_URL, wait_until="networkidle", timeout=40_000)
            await asyncio.sleep(2)  # let React re-render settle

            # If we captured useful API data, parse it
            if captured_api_data:
                projects = self._parse_api_projects(captured_api_data)
                if projects:
                    self.log.info("brigade.api_data_captured", count=len(projects))
                    await page.close()
                    return projects

            # DOM fallback
            projects = await self._parse_listing_dom(page)
            await page.close()
            return projects

        except Exception as exc:
            self.log.error("brigade.listing_error", error=str(exc))
            await page.close()
            raise

    def _parse_api_projects(self, data: list[dict[str, Any]]) -> list[RawProject]:
        """Parse raw API JSON into RawProject objects."""
        projects: list[RawProject] = []
        for item in data:
            name = (
                item.get("projectName")
                or item.get("name")
                or item.get("title")
                or ""
            ).strip()
            if not name:
                continue

            url_path = (
                item.get("url")
                or item.get("projectUrl")
                or item.get("slug")
                or ""
            )
            full_url = url_path if url_path.startswith("http") else f"{DETAIL_BASE}{url_path}"

            locality = (
                item.get("location")
                or item.get("locality")
                or item.get("area")
                or ""
            ).strip()

            configs_raw: list[str] = []
            config_field = item.get("configuration") or item.get("bhk") or item.get("unitTypes") or []
            if isinstance(config_field, str):
                configs_raw = [c.strip() for c in re.split(r"[,/&|]", config_field) if c.strip()]
            elif isinstance(config_field, list):
                configs_raw = [str(c) for c in config_field]

            projects.append(
                RawProject(
                    name=name,
                    url=full_url,
                    builder_slug=self.builder_slug,
                    city="Bengaluru",
                    locality=locality,
                    micro_market=locality,
                    configurations_raw=configs_raw,
                    price_min_raw=str(item.get("priceFrom") or item.get("minPrice") or ""),
                    price_max_raw=str(item.get("priceTo") or item.get("maxPrice") or ""),
                    status_raw=str(item.get("status") or item.get("projectStatus") or ""),
                    rera_number=str(item.get("reraNumber") or item.get("rera") or ""),
                )
            )
        return projects

    async def _parse_listing_dom(self, page: Page) -> list[RawProject]:
        """DOM extraction fallback for the ongoing projects page."""
        self.log.info("brigade.dom_fallback_started")

        # Brigade renders project cards — try multiple selector strategies
        card_selectors = [
            ".project-card",
            ".property-card",
            "[class*='project-card']",
            "[class*='ProjectCard']",
            ".listing-card",
            "article.project",
            "[data-project]",
            ".card.project",
        ]

        cards = []
        for sel in card_selectors:
            cards = await page.query_selector_all(sel)
            if cards:
                self.log.info("brigade.dom_selector_matched", selector=sel, count=len(cards))
                break

        if not cards:
            # Last resort: grab all anchor tags that look like project URLs
            self.log.warning("brigade.no_cards_found_trying_links")
            return await self._extract_from_links(page)

        projects: list[RawProject] = []
        for card in cards:
            try:
                # Name
                name = ""
                for name_sel in ["h2", "h3", ".project-name", ".title", "[class*='name']"]:
                    el = await card.query_selector(name_sel)
                    if el:
                        name = (await el.text_content() or "").strip()
                        if name:
                            break
                if not name:
                    continue

                # URL
                link_el = await card.query_selector("a[href]")
                href = ""
                if link_el:
                    href = await link_el.get_attribute("href") or ""
                full_url = href if href.startswith("http") else f"{DETAIL_BASE}{href}"

                # Location
                locality = ""
                for loc_sel in [".location", ".locality", "[class*='location']", "[class*='area']"]:
                    el = await card.query_selector(loc_sel)
                    if el:
                        locality = (await el.text_content() or "").strip()
                        if locality:
                            break

                # Configurations
                configs_raw: list[str] = []
                for cfg_sel in [".configuration", ".bhk", "[class*='config']", "[class*='bhk']"]:
                    els = await card.query_selector_all(cfg_sel)
                    for el in els:
                        txt = (await el.text_content() or "").strip()
                        if txt and re.search(r"\d\s*BHK", txt, re.I):
                            configs_raw.append(txt)
                    if configs_raw:
                        break

                # Price
                price_text = ""
                for price_sel in [".price", "[class*='price']", ".cost", "[class*='cost']"]:
                    el = await card.query_selector(price_sel)
                    if el:
                        price_text = (await el.text_content() or "").strip()
                        if price_text:
                            break

                # Image
                img_urls: list[str] = []
                img_el = await card.query_selector("img[src]")
                if img_el:
                    src = await img_el.get_attribute("src") or ""
                    if src and not src.endswith(".svg"):
                        img_urls.append(src if src.startswith("http") else f"{DETAIL_BASE}{src}")

                projects.append(
                    RawProject(
                        name=name,
                        url=full_url,
                        builder_slug=self.builder_slug,
                        city="Bengaluru",
                        locality=locality,
                        micro_market=self._infer_micro_market(locality),
                        configurations_raw=configs_raw,
                        price_min_raw=price_text,
                        image_urls=img_urls,
                    )
                )
            except Exception as exc:
                self.log.warning("brigade.card_parse_error", error=str(exc))
                continue

        return projects

    async def _extract_from_links(self, page: Page) -> list[RawProject]:
        """Last-resort: collect all links that match Brigade project URL pattern."""
        links = await page.query_selector_all("a[href*='/residential']")
        seen: set[str] = set()
        projects: list[RawProject] = []
        for link in links[:30]:  # cap to prevent runaway
            href = await link.get_attribute("href") or ""
            full_url = href if href.startswith("http") else f"{DETAIL_BASE}{href}"
            if full_url in seen or not href:
                continue
            seen.add(full_url)
            name_text = (await link.text_content() or "").strip()
            if name_text and len(name_text) > 5:
                projects.append(
                    RawProject(
                        name=name_text,
                        url=full_url,
                        builder_slug=self.builder_slug,
                        city="Bengaluru",
                    )
                )
        return projects

    # ── Project details ────────────────────────────────────────────────────────

    async def get_project_details(self, project: RawProject) -> ProjectDetails:
        page = await self.session.new_page()
        try:
            await page.goto(project.url, wait_until="domcontentloaded", timeout=35_000)
            await asyncio.sleep(1)

            details = ProjectDetails(
                name=project.name,
                url=project.url,
                builder_slug=self.builder_slug,
                city=project.city or "Bengaluru",
                locality=project.locality,
                micro_market=project.micro_market,
                configurations_raw=project.configurations_raw,
                price_min_raw=project.price_min_raw,
                price_max_raw=project.price_max_raw,
                status_raw=project.status_raw,
                image_urls=project.image_urls,
                rera_number=project.rera_number,
            )

            # Description
            details.description = await self._try_selectors(
                page,
                ".project-description",
                ".description",
                "[class*='description']",
                ".overview-content",
                "[class*='overview']",
                ".about-project",
                timeout=4000,
            )

            # Location refinement
            locality_text = await self._try_selectors(
                page,
                ".project-location",
                ".location",
                "[class*='location']",
                "[class*='area']",
                timeout=3000,
            )
            if locality_text and not details.locality:
                details.locality = locality_text
                details.micro_market = self._infer_micro_market(locality_text)

            # RERA
            if not details.rera_number:
                rera_text = await self._try_selectors(
                    page,
                    "[class*='rera']",
                    "[class*='RERA']",
                    ".rera-number",
                    timeout=3000,
                )
                if rera_text:
                    m = re.search(r"PRM/KA/RERA/\d+/\w+|PR\d+/\d+|[A-Z]{2}\d{5}", rera_text)
                    details.rera_number = m.group(0) if m else rera_text

            # Possession date
            details.possession_date_raw = await self._try_selectors(
                page,
                "[class*='possession']",
                "[class*='handover']",
                "[class*='completion']",
                timeout=3000,
            )

            # Units / configurations
            details.units = await self._extract_units(page)
            if not details.configurations_raw:
                details.configurations_raw = list(
                    {u.unit_type_raw for u in details.units if u.unit_type_raw}
                )

            # Amenities
            details.amenities_raw = await self._extract_amenities(page)

            # Brochure
            brochure_el = await page.query_selector("a[href*='.pdf'], a[href*='brochure']")
            if brochure_el:
                href = await brochure_el.get_attribute("href") or ""
                details.brochure_url = href if href.startswith("http") else f"{DETAIL_BASE}{href}"

            return details

        finally:
            await page.close()

    async def _extract_units(self, page: Page) -> list[RawUnit]:
        """Extract unit/configuration rows from the project detail page."""
        units: list[RawUnit] = []

        # Strategy 1: table rows with BHK info
        rows = await page.query_selector_all("table tr, .unit-row, [class*='unit-row'], [class*='config-row']")
        for row in rows:
            text = (await row.text_content() or "").strip()
            if not re.search(r"\d\s*BHK", text, re.I):
                continue
            cells = await row.query_selector_all("td, [class*='cell']")
            cell_texts = [(await c.text_content() or "").strip() for c in cells]

            bhk_text = next((t for t in cell_texts if re.search(r"\d\s*BHK", t, re.I)), text)
            area_text = next((t for t in cell_texts if re.search(r"\d[\d,.]*\s*(?:sq|sft)", t, re.I)), None)
            price_text = next((t for t in cell_texts if "₹" in t or re.search(r"\d+\s*(?:Cr|L)", t, re.I)), None)

            units.append(
                RawUnit(
                    unit_type_raw=bhk_text,
                    super_built_up_area_raw=area_text,
                    price_raw=price_text,
                )
            )

        # Strategy 2: configuration cards (common in Brigade's project pages)
        if not units:
            config_cards = await page.query_selector_all(
                ".config-card, [class*='config-card'], .floor-plan-card, [class*='floor-plan']"
            )
            for card in config_cards:
                text = (await card.text_content() or "").strip()
                bhk_m = re.search(r"\d\s*BHK", text, re.I)
                area_m = re.search(r"([\d,]+)\s*sq\.?ft", text, re.I)
                price_m = re.search(r"₹[\d.]+\s*(?:Cr|L)", text, re.I)

                if bhk_m:
                    units.append(
                        RawUnit(
                            unit_type_raw=bhk_m.group(0),
                            super_built_up_area_raw=area_m.group(0) if area_m else None,
                            price_raw=price_m.group(0) if price_m else None,
                        )
                    )

        # Strategy 3: scrape from full page text using regex
        if not units:
            full_text = await page.text_content("body") or ""
            for m in re.finditer(
                r"(\d\s*BHK)[^\n]*?([\d,]+\s*sq\.?ft)[^\n]*?(₹[\d.]+\s*(?:Cr|L))",
                full_text,
                re.I,
            ):
                units.append(
                    RawUnit(
                        unit_type_raw=m.group(1).strip(),
                        super_built_up_area_raw=m.group(2).strip(),
                        price_raw=m.group(3).strip(),
                    )
                )

        return units

    async def _extract_amenities(self, page: Page) -> list[str]:
        amenities: list[str] = []
        for sel in [
            ".amenity-item",
            "[class*='amenity']",
            ".feature-item",
            "[class*='feature']",
            "li[class*='amenity']",
        ]:
            els = await page.query_selector_all(sel)
            for el in els:
                text = (await el.text_content() or "").strip()
                if text and len(text) < 80:
                    amenities.append(text)
            if amenities:
                break
        return list(dict.fromkeys(amenities))  # deduplicate preserving order

    @staticmethod
    def _infer_micro_market(locality: str) -> Optional[str]:
        """Map raw locality string to a known Bengaluru micro-market."""
        if not locality:
            return None
        loc_lower = locality.lower()
        mapping = {
            "whitefield": "East Bengaluru",
            "sarjapur": "East Bengaluru",
            "mahadevapura": "East Bengaluru",
            "koramangala": "South Bengaluru",
            "hsr layout": "South Bengaluru",
            "btm": "South Bengaluru",
            "jp nagar": "South Bengaluru",
            "jayanagar": "South Bengaluru",
            "bannerghatta": "South Bengaluru",
            "electronic city": "South Bengaluru",
            "hebbal": "North Bengaluru",
            "yelahanka": "North Bengaluru",
            "devanahalli": "North Bengaluru",
            "thanisandra": "North Bengaluru",
            "kanakapura": "South Bengaluru",
            "banashankari": "South Bengaluru",
            "rajajinagar": "West Bengaluru",
            "malleshwaram": "West Bengaluru",
        }
        for key, micro in mapping.items():
            if key in loc_lower:
                return micro
        return "Bengaluru"

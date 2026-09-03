"""Prestige Group scraper.

Prestige's site (prestigeconstructions.com) is a mix of server-rendered HTML
and lazy-loaded sections. This scraper:
1. Navigates to the ongoing-projects listing.
2. Handles infinite-scroll / load-more pagination.
3. Extracts project details from individual project pages.

Target listing:
    https://www.prestigeconstructions.com/ongoing-projects/
"""

from __future__ import annotations

import asyncio
import re
from typing import Optional

import structlog
from playwright.async_api import Page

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

LISTING_URL = "https://www.prestigeconstructions.com/ongoing-projects/"
DETAIL_BASE = "https://www.prestigeconstructions.com"


class PrestigeScraper(BaseBuilderScraper):
    """Scraper for Prestige Group residential projects."""

    builder_slug = "prestige"
    builder_name = "Prestige Group"
    base_url = "https://www.prestigeconstructions.com"

    # ── Project listing ────────────────────────────────────────────────────────

    async def get_project_list(self) -> list[RawProject]:
        page = await self.session.new_page()
        try:
            await page.goto(LISTING_URL, wait_until="domcontentloaded", timeout=40_000)
            await asyncio.sleep(2)

            # Dismiss cookie/popup if present
            for dismiss_sel in [
                "button[aria-label*='close']",
                ".popup-close",
                ".modal-close",
                "[class*='close-btn']",
                "#cookie-accept",
            ]:
                btn = await page.query_selector(dismiss_sel)
                if btn:
                    try:
                        await btn.click(timeout=2000)
                        await asyncio.sleep(0.5)
                    except Exception:
                        pass
                    break

            # Handle load-more / infinite scroll
            await self._load_all_projects(page)

            return await self._parse_listing_dom(page)

        except Exception as exc:
            self.log.error("prestige.listing_error", error=str(exc))
            await page.close()
            raise
        finally:
            await page.close()

    async def _load_all_projects(self, page: Page, max_clicks: int = 10) -> None:
        """Click 'Load More' or scroll until all projects are visible."""
        load_more_selectors = [
            "button[class*='load-more']",
            "a[class*='load-more']",
            ".load-more",
            "[class*='LoadMore']",
            "button:has-text('Load More')",
            "button:has-text('View More')",
            "button:has-text('Show More')",
        ]
        for _ in range(max_clicks):
            clicked = False
            for sel in load_more_selectors:
                btn = await page.query_selector(sel)
                if btn:
                    is_visible = await btn.is_visible()
                    if is_visible:
                        await btn.scroll_into_view_if_needed()
                        await btn.click()
                        await asyncio.sleep(1.5)
                        clicked = True
                        break
            if not clicked:
                # Try scroll-to-bottom approach
                prev_height = await page.evaluate("document.body.scrollHeight")
                await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                await asyncio.sleep(1)
                new_height = await page.evaluate("document.body.scrollHeight")
                if new_height == prev_height:
                    break  # no more content

    async def _parse_listing_dom(self, page: Page) -> list[RawProject]:
        """Extract project cards from the Prestige listing page DOM."""
        # Multiple selector strategies for Prestige's card layout
        card_selectors = [
            ".project-box",
            ".project-card",
            ".property-card",
            "[class*='project-box']",
            "[class*='ProjectBox']",
            "[class*='project-listing']",
            ".listing-item",
            ".post-card",
            "article.project",
            ".grid-item.project",
        ]

        cards = []
        for sel in card_selectors:
            cards = await page.query_selector_all(sel)
            if len(cards) >= 2:
                self.log.info("prestige.dom_selector_matched", selector=sel, count=len(cards))
                break

        if not cards:
            self.log.warning("prestige.no_cards_found_trying_links")
            return await self._extract_from_links(page)

        projects: list[RawProject] = []
        for card in cards:
            try:
                project = await self._parse_card(card)
                if project:
                    projects.append(project)
            except Exception as exc:
                self.log.warning("prestige.card_error", error=str(exc))

        return projects

    async def _parse_card(self, card: object) -> Optional[RawProject]:
        """Parse a single project card element."""
        # Project name
        name = ""
        for sel in ["h2", "h3", "h4", ".project-name", ".title", "[class*='project-name']", "[class*='name']"]:
            el = await card.query_selector(sel)
            if el:
                name = (await el.text_content() or "").strip()
                if name and len(name) > 3:
                    break
        if not name:
            return None

        # Detail URL
        link_el = await card.query_selector("a[href]")
        href = ""
        if link_el:
            href = await link_el.get_attribute("href") or ""
        full_url = href if href.startswith("http") else f"{DETAIL_BASE}{href}"

        # Location
        locality = ""
        for sel in [
            ".location",
            ".locality",
            "[class*='location']",
            "[class*='locality']",
            "[class*='area']",
            "address",
        ]:
            el = await card.query_selector(sel)
            if el:
                locality = (await el.text_content() or "").strip()
                if locality:
                    break

        # Configurations
        configs_raw: list[str] = []
        for cfg_sel in [".configuration", "[class*='config']", "[class*='bhk']", "[class*='unit']"]:
            els = await card.query_selector_all(cfg_sel)
            for el in els:
                txt = (await el.text_content() or "").strip()
                if re.search(r"\d\s*BHK", txt, re.I):
                    configs_raw.append(txt)
            if configs_raw:
                break
        # Also scan full card text for BHK patterns
        if not configs_raw:
            full_text = (await card.text_content() or "")
            configs_raw = re.findall(r"\d\s*BHK", full_text, re.I)

        # Price
        price_text = ""
        for sel in [".price", "[class*='price']", "[class*='cost']", "[class*='amount']"]:
            el = await card.query_selector(sel)
            if el:
                price_text = (await el.text_content() or "").strip()
                if price_text:
                    break

        # Status
        status_text = ""
        for sel in [".status", "[class*='status']", "[class*='possession']"]:
            el = await card.query_selector(sel)
            if el:
                status_text = (await el.text_content() or "").strip()
                if status_text:
                    break

        # Image
        img_urls: list[str] = []
        for img_sel in ["img[src]", "img[data-src]", "[style*='background-image']"]:
            img_el = await card.query_selector(img_sel)
            if img_el:
                src = (
                    await img_el.get_attribute("src")
                    or await img_el.get_attribute("data-src")
                    or ""
                )
                if src and not src.endswith(".svg") and "placeholder" not in src.lower():
                    img_urls.append(src if src.startswith("http") else f"{DETAIL_BASE}{src}")
                    break

        return RawProject(
            name=name,
            url=full_url,
            builder_slug=self.builder_slug,
            city="Bengaluru",
            locality=locality,
            micro_market=self._infer_micro_market(locality),
            configurations_raw=list(set(configs_raw)),
            price_min_raw=price_text,
            status_raw=status_text,
            image_urls=img_urls,
        )

    async def _extract_from_links(self, page: Page) -> list[RawProject]:
        """Last-resort: collect project links from anchor tags."""
        links = await page.query_selector_all("a[href*='project'], a[href*='prestige-']")
        seen: set[str] = set()
        projects: list[RawProject] = []
        for link in links[:40]:
            href = await link.get_attribute("href") or ""
            full_url = href if href.startswith("http") else f"{DETAIL_BASE}{href}"
            if full_url in seen or not href or "ongoing-projects" in href:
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
                ".overview p",
                ".about-project",
                "section.overview",
                timeout=4000,
            )

            # Location refinement
            locality_text = await self._try_selectors(
                page,
                ".project-location",
                ".location",
                "[class*='location']",
                "address",
                timeout=3000,
            )
            if locality_text and not details.locality:
                details.locality = locality_text
                details.micro_market = self._infer_micro_market(locality_text)

            # RERA
            rera_text = await self._try_selectors(
                page,
                "[class*='rera']",
                "[class*='RERA']",
                ".rera-number",
                ".project-rera",
                timeout=3000,
            )
            if rera_text:
                m = re.search(r"PRM/KA/RERA/\d+/\w+|PR\d+/\d+|[A-Z]{2}\d{5}", rera_text)
                details.rera_number = m.group(0) if m else rera_text

            # Possession / completion date
            details.possession_date_raw = await self._try_selectors(
                page,
                "[class*='possession']",
                "[class*='completion']",
                "[class*='handover']",
                timeout=3000,
            )

            # Units
            details.units = await self._extract_units(page)
            if not details.configurations_raw and details.units:
                details.configurations_raw = list(
                    {u.unit_type_raw for u in details.units if u.unit_type_raw}
                )

            # Amenities
            details.amenities_raw = await self._extract_amenities(page)

            # Total units
            total_units_text = await self._try_selectors(
                page,
                "[class*='total-unit']",
                "[class*='totalunit']",
                "[class*='units']",
                timeout=3000,
            )
            if total_units_text:
                m = re.search(r"\d+", total_units_text.replace(",", ""))
                details.total_units_raw = m.group(0) if m else total_units_text

            # Brochure PDF
            brochure_el = await page.query_selector("a[href*='.pdf'], a[href*='brochure'], a[href*='Brochure']")
            if brochure_el:
                href = await brochure_el.get_attribute("href") or ""
                details.brochure_url = href if href.startswith("http") else f"{DETAIL_BASE}{href}"

            # Coordinates from Google Maps embed
            maps_el = await page.query_selector("iframe[src*='maps.google'], iframe[src*='google.com/maps']")
            if maps_el:
                maps_src = await maps_el.get_attribute("src") or ""
                lat, lon = self._extract_coordinates(maps_src)
                details.latitude = lat
                details.longitude = lon

            return details

        finally:
            await page.close()

    async def _extract_units(self, page: Page) -> list[RawUnit]:
        """Extract unit configurations from the project detail page."""
        units: list[RawUnit] = []

        # Strategy 1: specification table
        rows = await page.query_selector_all("table tr, .spec-row, [class*='spec-row'], .unit-details tr")
        for row in rows:
            text = (await row.text_content() or "").strip()
            if not re.search(r"\d\s*BHK", text, re.I):
                continue
            cells = await row.query_selector_all("td, th, [class*='cell']")
            cell_texts = [(await c.text_content() or "").strip() for c in cells]

            bhk_text = next((t for t in cell_texts if re.search(r"\d\s*BHK", t, re.I)), "")
            area_text = next((t for t in cell_texts if re.search(r"\d[\d,.]*\s*(?:sq|sft)", t, re.I)), None)
            price_text = next(
                (t for t in cell_texts if "₹" in t or re.search(r"\d+\s*(?:Cr|L)", t, re.I)), None
            )

            if bhk_text:
                units.append(
                    RawUnit(
                        unit_type_raw=bhk_text,
                        super_built_up_area_raw=area_text,
                        price_raw=price_text,
                    )
                )

        # Strategy 2: config/plan cards
        if not units:
            plan_cards = await page.query_selector_all(
                ".plan-card, [class*='plan-card'], .floor-plan-item, [class*='floor-plan'], .unit-card"
            )
            for card in plan_cards:
                text = (await card.text_content() or "").strip()
                bhk_m = re.search(r"\d\s*BHK", text, re.I)
                area_m = re.search(r"([\d,]+)\s*sq\.?ft", text, re.I)
                price_m = re.search(r"₹\s*[\d.]+\s*(?:Cr|L)", text, re.I)
                if bhk_m:
                    units.append(
                        RawUnit(
                            unit_type_raw=bhk_m.group(0).strip(),
                            super_built_up_area_raw=area_m.group(0) if area_m else None,
                            price_raw=price_m.group(0) if price_m else None,
                        )
                    )

        # Strategy 3: regex sweep on full page text
        if not units:
            full_text = await page.text_content("body") or ""
            matches = re.findall(
                r"(\d\s*BHK)\s*[|–-]?\s*([\d,]+\s*sq\.?ft)[^₹\n]*?(₹\s*[\d.]+\s*(?:Cr|L))?",
                full_text,
                re.I,
            )
            for bhk, area, price in matches:
                units.append(
                    RawUnit(
                        unit_type_raw=bhk.strip(),
                        super_built_up_area_raw=area.strip(),
                        price_raw=price.strip() if price else None,
                    )
                )

        return units

    async def _extract_amenities(self, page: Page) -> list[str]:
        amenities: list[str] = []
        for sel in [
            ".amenity",
            "[class*='amenity']",
            ".feature",
            "[class*='feature-item']",
            "li[class*='amenity']",
            ".facilities li",
            "[class*='facility']",
        ]:
            els = await page.query_selector_all(sel)
            for el in els:
                text = (await el.text_content() or "").strip()
                if text and 3 < len(text) < 80:
                    amenities.append(text)
            if amenities:
                break
        return list(dict.fromkeys(amenities))

    @staticmethod
    def _extract_coordinates(maps_src: str) -> tuple[Optional[float], Optional[float]]:
        """Parse lat/lon from a Google Maps embed URL."""
        # q=12.9715987,77.5945627 or ll=12.9715987,77.5945627
        m = re.search(r"(?:q|ll|center)=([-\d.]+)[,+]([-\d.]+)", maps_src)
        if m:
            try:
                return float(m.group(1)), float(m.group(2))
            except ValueError:
                pass
        return None, None

    @staticmethod
    def _infer_micro_market(locality: str) -> Optional[str]:
        if not locality:
            return None
        loc_lower = locality.lower()
        mapping = {
            "whitefield": "East Bengaluru",
            "sarjapur": "East Bengaluru",
            "varthur": "East Bengaluru",
            "mahadevapura": "East Bengaluru",
            "marathahalli": "East Bengaluru",
            "koramangala": "South Bengaluru",
            "hsr layout": "South Bengaluru",
            "btm": "South Bengaluru",
            "jp nagar": "South Bengaluru",
            "jayanagar": "South Bengaluru",
            "bannerghatta": "South Bengaluru",
            "electronic city": "South Bengaluru",
            "kanakapura": "South Bengaluru",
            "hebbal": "North Bengaluru",
            "yelahanka": "North Bengaluru",
            "devanahalli": "North Bengaluru",
            "thanisandra": "North Bengaluru",
            "bagalur": "North Bengaluru",
            "rajajinagar": "West Bengaluru",
            "malleshwaram": "West Bengaluru",
            "indiranagar": "Central Bengaluru",
            "ulsoor": "Central Bengaluru",
            "mg road": "Central Bengaluru",
        }
        for key, micro in mapping.items():
            if key in loc_lower:
                return micro
        return "Bengaluru"

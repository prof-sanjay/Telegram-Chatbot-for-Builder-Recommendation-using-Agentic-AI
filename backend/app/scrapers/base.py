"""Abstract base classes and shared data models for all builder scrapers.

Each builder gets a concrete subclass. The normalizer pipeline consumes
RawProject / ProjectDetails dataclasses returned from these scrapers.
"""

from __future__ import annotations

import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional

import structlog
from playwright.async_api import (
    Browser,
    BrowserContext,
    Page,
    Playwright,
    async_playwright,
)

from app.config import get_settings

log = structlog.get_logger(__name__)


# ── Raw data models (pre-normalisation) ───────────────────────────────────────

@dataclass
class RawUnit:
    """A single apartment configuration as scraped (not yet normalised)."""
    unit_type_raw: str                         # "3 BHK", "3BHK", "3 Bedroom" etc.
    carpet_area_raw: Optional[str] = None      # "1,450 sq.ft"
    built_up_area_raw: Optional[str] = None
    super_built_up_area_raw: Optional[str] = None
    price_raw: Optional[str] = None            # "₹1.45 Cr", "1,45,00,000"
    price_per_sqft_raw: Optional[str] = None
    floor_plan_url: Optional[str] = None
    facing: Optional[str] = None
    is_available: bool = True


@dataclass
class RawProject:
    """Minimal project data from the listing page."""
    name: str
    url: str                                   # full URL to the project detail page
    builder_slug: str
    city: Optional[str] = None
    locality: Optional[str] = None
    micro_market: Optional[str] = None
    configurations_raw: list[str] = field(default_factory=list)   # ["2 BHK", "3 BHK"]
    price_min_raw: Optional[str] = None
    price_max_raw: Optional[str] = None
    status_raw: Optional[str] = None
    image_urls: list[str] = field(default_factory=list)
    rera_number: Optional[str] = None


@dataclass
class ProjectDetails(RawProject):
    """Full project data from the detail page."""
    description: Optional[str] = None
    units: list[RawUnit] = field(default_factory=list)
    amenities_raw: list[str] = field(default_factory=list)
    possession_date_raw: Optional[str] = None
    total_units_raw: Optional[str] = None
    launched_date_raw: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    brochure_url: Optional[str] = None
    tower_names: list[str] = field(default_factory=list)


# ── Normalisation helpers ──────────────────────────────────────────────────────

def normalise_bedrooms(raw: str) -> Optional[int]:
    """Extract bedroom count from free-text: '3 BHK', '3BHK', '3 Bedroom' → 3."""
    if not raw:
        return None
    m = re.search(r"(\d+)\s*(?:BHK|bhk|Bhk|bedroom|Bedroom)", raw)
    return int(m.group(1)) if m else None


def normalise_price(raw: str) -> Optional[float]:
    """Convert Indian price notation to float (absolute rupees).

    Examples:
        ₹1.5 Cr  → 15_000_000.0
        1,50,00,000 → 15_000_000.0
        150 Lakhs  → 15_000_000.0
        95 L       → 9_500_000.0
    """
    if not raw:
        return None
    raw = raw.replace("₹", "").replace(",", "").strip()

    cr = re.search(r"([\d.]+)\s*(?:Cr|cr|crore|Crore)", raw)
    if cr:
        return float(cr.group(1)) * 1_00_00_000

    lakh = re.search(r"([\d.]+)\s*(?:L|l|Lakh|lakh|Lakhs|lakhs)", raw)
    if lakh:
        return float(lakh.group(1)) * 1_00_000

    # plain number
    m = re.search(r"[\d.]+", raw)
    return float(m.group()) if m else None


def normalise_area_sqft(raw: str) -> Optional[float]:
    """Convert area strings to sqft float.

    Examples: '1,450 sq.ft' → 1450.0, '134.7 sqm' → 1450.0 (approx)
    """
    if not raw:
        return None
    raw_clean = raw.replace(",", "").lower()

    sqm = re.search(r"([\d.]+)\s*(?:sqm|sq\.m|m²|m2)", raw_clean)
    if sqm:
        return round(float(sqm.group(1)) * 10.764, 2)

    sqft = re.search(r"([\d.]+)\s*(?:sq\.ft|sqft|sq ft|sft|ft²|ft2)?", raw_clean)
    return float(sqft.group(1)) if sqft else None


# ── Browser context manager ───────────────────────────────────────────────────

class BrowserSession:
    """Manages a shared Playwright Chromium browser for the scraping session."""

    def __init__(self) -> None:
        self._playwright: Optional[Playwright] = None
        self._browser: Optional[Browser] = None
        self._context: Optional[BrowserContext] = None

    async def __aenter__(self) -> "BrowserSession":
        settings = get_settings()
        self._playwright = await async_playwright().start()
        self._browser = await self._playwright.chromium.launch(
            headless=settings.scraper_headless,
            slow_mo=settings.scraper_slow_mo,
            args=[
                "--no-sandbox",
                "--disable-setuid-sandbox",
                "--disable-blink-features=AutomationControlled",
            ],
        )
        self._context = await self._browser.new_context(
            viewport={"width": 1440, "height": 900},
            user_agent=(
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/121.0.0.0 Safari/537.36"
            ),
            locale="en-IN",
            timezone_id="Asia/Kolkata",
            java_script_enabled=True,
            accept_downloads=False,
        )
        # Block images, fonts, and stylesheets to speed up scraping
        await self._context.route(
            "**/*.{png,jpg,jpeg,gif,webp,svg,ico,woff,woff2,ttf,otf,css}",
            lambda route: route.abort(),
        )
        return self

    async def __aexit__(self, *_: object) -> None:
        if self._context:
            await self._context.close()
        if self._browser:
            await self._browser.close()
        if self._playwright:
            await self._playwright.stop()

    async def new_page(self) -> Page:
        assert self._context is not None, "BrowserSession not started"
        page = await self._context.new_page()
        settings = get_settings()
        page.set_default_timeout(settings.scraper_timeout_ms)
        page.set_default_navigation_timeout(settings.scraper_timeout_ms)
        return page


# ── Abstract scraper base ─────────────────────────────────────────────────────

class BaseBuilderScraper(ABC):
    """All builder scrapers inherit from this class.

    Subclasses must implement get_project_list() and get_project_details().
    The runner calls them in sequence; any partial result is better than none.
    """

    builder_slug: str  # override in subclass
    builder_name: str
    base_url: str

    def __init__(self, session: BrowserSession) -> None:
        self.session = session
        self.log = structlog.get_logger(self.__class__.__name__)

    @abstractmethod
    async def get_project_list(self) -> list[RawProject]:
        """Return a list of projects from the builder's listing page.

        Should return partial results on failure rather than raising.
        """
        ...

    @abstractmethod
    async def get_project_details(self, project: RawProject) -> ProjectDetails:
        """Fetch full details for a single project.

        Should populate as many fields as possible; missing fields stay None.
        """
        ...

    async def scrape_all(self) -> list[ProjectDetails]:
        """Orchestrate listing → details for all projects.

        Returns whatever was successfully scraped even on partial failure.
        """
        results: list[ProjectDetails] = []
        try:
            projects = await self.get_project_list()
        except Exception as exc:
            self.log.error("scraper.listing_failed", error=str(exc))
            return []

        self.log.info("scraper.listing_done", count=len(projects))

        for raw in projects:
            try:
                details = await self.get_project_details(raw)
                results.append(details)
                self.log.info(
                    "scraper.project_scraped",
                    name=details.name,
                    units=len(details.units),
                )
            except Exception as exc:
                self.log.warning(
                    "scraper.project_failed",
                    name=raw.name,
                    url=raw.url,
                    error=str(exc),
                )
                # Promote the raw listing data to a ProjectDetails with defaults
                results.append(
                    ProjectDetails(
                        name=raw.name,
                        url=raw.url,
                        builder_slug=raw.builder_slug,
                        city=raw.city,
                        locality=raw.locality,
                        micro_market=raw.micro_market,
                        configurations_raw=raw.configurations_raw,
                        price_min_raw=raw.price_min_raw,
                        price_max_raw=raw.price_max_raw,
                        status_raw=raw.status_raw,
                        image_urls=raw.image_urls,
                        rera_number=raw.rera_number,
                    )
                )

        return results

    async def _safe_text(self, page: Page, selector: str, *, timeout: int = 5000) -> Optional[str]:
        """Return stripped text from selector, or None if not found."""
        try:
            el = await page.wait_for_selector(selector, timeout=timeout)
            if el:
                return (await el.text_content() or "").strip() or None
        except Exception:
            pass
        return None

    async def _try_selectors(self, page: Page, *selectors: str, timeout: int = 3000) -> Optional[str]:
        """Try multiple CSS selectors in order; return text from the first match."""
        for sel in selectors:
            text = await self._safe_text(page, sel, timeout=timeout)
            if text:
                return text
        return None

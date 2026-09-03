from app.scrapers.brigade import BrigadeScraper
from app.scrapers.prestige import PrestigeScraper

SCRAPER_REGISTRY: dict[str, type] = {
    "brigade": BrigadeScraper,
    "prestige": PrestigeScraper,
}

__all__ = ["BrigadeScraper", "PrestigeScraper", "SCRAPER_REGISTRY"]

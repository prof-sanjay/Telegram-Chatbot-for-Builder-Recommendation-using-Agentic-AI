"""
Demo data seeder — populates the DB with realistic Bengaluru projects so the
dashboard looks great without running the actual scrapers.

Run:
    docker compose exec backend python -m scripts.seed_demo
    # or
    python backend/scripts/seed_demo.py
"""

from __future__ import annotations

import asyncio
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

# Allow running as a standalone script
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import structlog
from sqlalchemy import select, text

from app.config import get_settings
from app.database import get_session
from app.models.properties import (
    Amenity,
    AmenityCategory,
    Builder,
    MicroMarketScore,
    PriceHistory,
    Project,
    ProjectAmenity,
    ProjectStatus,
    ProjectType,
    Tower,
    Unit,
)

log = structlog.get_logger(__name__)

# ── Demo builders ──────────────────────────────────────────────────────────────

BUILDERS = [
    {"name": "Brigade Group",      "slug": "brigade",   "reputation_score": 9.2,
     "website_url": "https://www.brigadegroup.com", "rera_registered": True},
    {"name": "Prestige Group",     "slug": "prestige",  "reputation_score": 9.0,
     "website_url": "https://www.prestigeconstructions.com", "rera_registered": True},
    {"name": "Sobha Limited",      "slug": "sobha",     "reputation_score": 9.4,
     "website_url": "https://www.sobha.com", "rera_registered": True},
    {"name": "Confident Group",    "slug": "confident", "reputation_score": 7.8,
     "website_url": "https://confidentgroup.com", "rera_registered": True},
    {"name": "Provident Housing",  "slug": "provident", "reputation_score": 7.5,
     "website_url": "https://providenthousing.com", "rera_registered": True},
]

# ── Amenity master list ────────────────────────────────────────────────────────

AMENITIES_MASTER = [
    ("Swimming Pool",          AmenityCategory.lifestyle),
    ("Gymnasium",              AmenityCategory.lifestyle),
    ("Club House",             AmenityCategory.lifestyle),
    ("Indoor Games Room",      AmenityCategory.lifestyle),
    ("Amphitheatre",           AmenityCategory.lifestyle),
    ("Party Hall",             AmenityCategory.lifestyle),
    ("Yoga Deck",              AmenityCategory.lifestyle),
    ("Jogging Track",          AmenityCategory.lifestyle),
    ("Children's Play Area",   AmenityCategory.basic),
    ("Landscaped Garden",      AmenityCategory.basic),
    ("Car Parking",            AmenityCategory.basic),
    ("Visitor Parking",        AmenityCategory.basic),
    ("24x7 Security",          AmenityCategory.security),
    ("CCTV Surveillance",      AmenityCategory.security),
    ("Video Door Phone",       AmenityCategory.security),
    ("Gated Community",        AmenityCategory.security),
    ("Solar Power",            AmenityCategory.sustainability),
    ("Rainwater Harvesting",   AmenityCategory.sustainability),
    ("EV Charging Points",     AmenityCategory.sustainability),
    ("Sewage Treatment Plant", AmenityCategory.sustainability),
    ("Metro Connectivity",     AmenityCategory.connectivity),
    ("Shuttle Service",        AmenityCategory.connectivity),
]

# ── Demo projects ──────────────────────────────────────────────────────────────
# Units: (type, beds, baths, sba_sqft, base_price_rupees)

PROJECTS = [
    # ── East Bengaluru ──────────────────────────────────────────────────────
    {
        "name": "Brigade Cornerstone",
        "slug": "brigade-cornerstone",
        "builder": "brigade",
        "city": "Bengaluru",
        "locality": "Whitefield",
        "micro_market": "East Bengaluru",
        "status": ProjectStatus.under_construction,
        "project_type": ProjectType.high_rise,
        "possession_date": "Dec 2026",
        "rera_number": "PRM/KA/RERA/1251/309/PR/200305/002828",
        "total_units": 480,
        "description": "Luxury high-rise towers in the heart of Whitefield IT corridor. "
                       "Brigade Cornerstone offers panoramic views and world-class amenities "
                       "within minutes of ITPL and major tech parks.",
        "units": [
            ("2BHK", 2, 2, 1250, 9_375_000),
            ("3BHK", 3, 3, 1650, 13_200_000),
            ("4BHK", 4, 4, 2200, 18_700_000),
        ],
        "amenity_names": ["Swimming Pool", "Gymnasium", "Club House", "Children's Play Area",
                          "24x7 Security", "CCTV Surveillance", "Solar Power", "EV Charging Points",
                          "Jogging Track", "Party Hall"],
    },
    {
        "name": "Prestige Park Grove",
        "slug": "prestige-park-grove",
        "builder": "prestige",
        "city": "Bengaluru",
        "locality": "Sarjapur Road",
        "micro_market": "East Bengaluru",
        "status": ProjectStatus.under_construction,
        "project_type": ProjectType.apartment,
        "possession_date": "Jun 2027",
        "rera_number": "PRM/KA/RERA/1251/309/PR/220115/004521",
        "total_units": 3200,
        "description": "Prestige Park Grove is a sprawling integrated township on Sarjapur Road "
                       "with over 3,200 homes, retail, and a school campus. One of Bengaluru's "
                       "largest residential developments.",
        "units": [
            ("2BHK", 2, 2, 1150, 8_050_000),
            ("3BHK", 3, 3, 1550, 11_625_000),
            ("3BHK + Study", 3, 3, 1750, 13_125_000),
            ("4BHK", 4, 4, 2300, 19_550_000),
        ],
        "amenity_names": ["Swimming Pool", "Gymnasium", "Club House", "Indoor Games Room",
                          "24x7 Security", "CCTV Surveillance", "Rainwater Harvesting",
                          "Solar Power", "Metro Connectivity", "Children's Play Area",
                          "Landscaped Garden", "Amphitheatre"],
    },
    {
        "name": "Sobha HRC Pristine",
        "slug": "sobha-hrc-pristine",
        "builder": "sobha",
        "city": "Bengaluru",
        "locality": "Marathahalli",
        "micro_market": "East Bengaluru",
        "status": ProjectStatus.ready_to_move,
        "project_type": ProjectType.apartment,
        "possession_date": "Ready to Move",
        "rera_number": "PRM/KA/RERA/1251/309/PR/190901/002244",
        "total_units": 390,
        "description": "Sobha HRC Pristine stands as a testament to Sobha's uncompromising "
                       "quality in construction. Located in Marathahalli, it offers excellent "
                       "connectivity to the Outer Ring Road and major IT corridors.",
        "units": [
            ("2BHK", 2, 2, 1300, 10_270_000),
            ("3BHK", 3, 3, 1700, 14_110_000),
        ],
        "amenity_names": ["Swimming Pool", "Gymnasium", "Club House", "Yoga Deck",
                          "24x7 Security", "CCTV Surveillance", "Video Door Phone",
                          "Gated Community", "EV Charging Points", "Landscaped Garden"],
    },
    # ── North Bengaluru ─────────────────────────────────────────────────────
    {
        "name": "Brigade Valencia",
        "slug": "brigade-valencia",
        "builder": "brigade",
        "city": "Bengaluru",
        "locality": "Hebbal",
        "micro_market": "North Bengaluru",
        "status": ProjectStatus.under_construction,
        "project_type": ProjectType.apartment,
        "possession_date": "Sep 2026",
        "rera_number": "PRM/KA/RERA/1251/309/PR/210603/003312",
        "total_units": 560,
        "description": "Brigade Valencia in Hebbal offers premium residences close to "
                       "Kempegowda International Airport and the Bangalore-Hyderabad highway. "
                       "Ideal for buyers seeking connectivity and capital appreciation.",
        "units": [
            ("2BHK", 2, 2, 1280, 11_520_000),
            ("3BHK", 3, 3, 1720, 16_340_000),
            ("4BHK", 4, 4, 2350, 23_500_000),
        ],
        "amenity_names": ["Swimming Pool", "Gymnasium", "Club House", "Party Hall",
                          "24x7 Security", "CCTV Surveillance", "Solar Power",
                          "Rainwater Harvesting", "EV Charging Points", "Shuttle Service"],
    },
    {
        "name": "Prestige Finsbury Park",
        "slug": "prestige-finsbury-park",
        "builder": "prestige",
        "city": "Bengaluru",
        "locality": "Bagalur",
        "micro_market": "North Bengaluru",
        "status": ProjectStatus.pre_launch,
        "project_type": ProjectType.apartment,
        "possession_date": "Mar 2028",
        "rera_number": None,
        "total_units": 1800,
        "description": "Prestige Finsbury Park is set to be one of North Bengaluru's landmark "
                       "projects near the Aerospace Park SEZ. With an upcoming metro station "
                       "planned nearby, it offers strong investment potential.",
        "units": [
            ("2BHK", 2, 2, 1100, 9_900_000),
            ("3BHK", 3, 3, 1500, 14_250_000),
            ("4BHK", 4, 4, 2100, 21_000_000),
        ],
        "amenity_names": ["Swimming Pool", "Gymnasium", "Club House", "Amphitheatre",
                          "24x7 Security", "Metro Connectivity", "Solar Power", "EV Charging Points"],
    },
    # ── South Bengaluru ─────────────────────────────────────────────────────
    {
        "name": "Brigade Nanda Heights",
        "slug": "brigade-nanda-heights",
        "builder": "brigade",
        "city": "Bengaluru",
        "locality": "JP Nagar",
        "micro_market": "South Bengaluru",
        "status": ProjectStatus.ready_to_move,
        "project_type": ProjectType.apartment,
        "possession_date": "Ready to Move",
        "rera_number": "PRM/KA/RERA/1251/309/PR/180201/001893",
        "total_units": 240,
        "description": "Brigade Nanda Heights in JP Nagar offers well-designed apartments "
                       "in one of South Bengaluru's most established residential zones. "
                       "Close to NICE Road and the proposed metro extension.",
        "units": [
            ("2BHK", 2, 2, 1200, 8_400_000),
            ("3BHK", 3, 3, 1580, 11_060_000),
        ],
        "amenity_names": ["Swimming Pool", "Gymnasium", "Children's Play Area",
                          "24x7 Security", "Gated Community", "Landscaped Garden",
                          "Rainwater Harvesting", "Car Parking"],
    },
    {
        "name": "Prestige Hillside Gateway",
        "slug": "prestige-hillside-gateway",
        "builder": "prestige",
        "city": "Bengaluru",
        "locality": "Bannerghatta Road",
        "micro_market": "South Bengaluru",
        "status": ProjectStatus.under_construction,
        "project_type": ProjectType.villa,
        "possession_date": "Dec 2025",
        "rera_number": "PRM/KA/RERA/1251/309/PR/210901/003756",
        "total_units": 180,
        "description": "An exclusive villa project on Bannerghatta Road with a forested "
                       "backdrop and natural light through careful plot orientation. "
                       "For buyers who want the quiet of South Bengaluru with city access.",
        "units": [
            ("3BHK Villa", 3, 3, 2200, 19_800_000),
            ("4BHK Villa", 4, 4, 2850, 28_500_000),
        ],
        "amenity_names": ["Swimming Pool", "Gymnasium", "Club House", "Yoga Deck",
                          "24x7 Security", "CCTV Surveillance", "Solar Power",
                          "Rainwater Harvesting", "EV Charging Points", "Landscaped Garden"],
    },
    # ── Central Bengaluru ───────────────────────────────────────────────────
    {
        "name": "Brigade Cosmopolis",
        "slug": "brigade-cosmopolis",
        "builder": "brigade",
        "city": "Bengaluru",
        "locality": "Old Airport Road",
        "micro_market": "Central Bengaluru",
        "status": ProjectStatus.under_construction,
        "project_type": ProjectType.high_rise,
        "possession_date": "Jun 2026",
        "rera_number": "PRM/KA/RERA/1251/309/PR/220305/004188",
        "total_units": 320,
        "description": "Brigade Cosmopolis on Old Airport Road offers premium urban living "
                       "in Central Bengaluru's most connected corridor. Minutes from the "
                       "CBD, metro, and major hospitals.",
        "units": [
            ("1BHK", 1, 1, 680, 8_840_000),
            ("2BHK", 2, 2, 1150, 16_100_000),
            ("3BHK", 3, 3, 1600, 24_000_000),
        ],
        "amenity_names": ["Swimming Pool", "Gymnasium", "Club House", "Indoor Games Room",
                          "24x7 Security", "CCTV Surveillance", "Video Door Phone",
                          "Metro Connectivity", "EV Charging Points", "Rooftop Garden"],
    },
    # ── West Bengaluru ──────────────────────────────────────────────────────
    {
        "name": "Confident Sirius",
        "slug": "confident-sirius",
        "builder": "confident",
        "city": "Bengaluru",
        "locality": "Kanakapura Road",
        "micro_market": "West Bengaluru",
        "status": ProjectStatus.under_construction,
        "project_type": ProjectType.apartment,
        "possession_date": "Mar 2027",
        "rera_number": "PRM/KA/RERA/1251/309/PR/211101/003891",
        "total_units": 410,
        "description": "Confident Sirius on Kanakapura Road brings affordable luxury to "
                       "West Bengaluru. Well-connected via NICE Road and the upcoming "
                       "Namma Metro Yellow Line extension.",
        "units": [
            ("2BHK", 2, 2, 1100, 6_050_000),
            ("3BHK", 3, 3, 1450, 8_700_000),
        ],
        "amenity_names": ["Swimming Pool", "Gymnasium", "Children's Play Area",
                          "24x7 Security", "Car Parking", "Landscaped Garden",
                          "Rainwater Harvesting", "Solar Power"],
    },
]

# ── Micro-market infrastructure baselines ─────────────────────────────────────

MARKET_SCORES = [
    {"micro_market": "North Bengaluru",   "demand": 9.2, "infra": 9.1, "momentum": 8.8, "supply": 7.5},
    {"micro_market": "East Bengaluru",    "demand": 8.8, "infra": 8.2, "momentum": 7.9, "supply": 9.0},
    {"micro_market": "Central Bengaluru", "demand": 7.5, "infra": 8.8, "momentum": 6.8, "supply": 5.0},
    {"micro_market": "South Bengaluru",   "demand": 7.8, "infra": 7.5, "momentum": 7.2, "supply": 6.8},
    {"micro_market": "West Bengaluru",    "demand": 6.2, "infra": 6.5, "momentum": 6.5, "supply": 5.5},
]


# ── Main seeder ────────────────────────────────────────────────────────────────

async def seed() -> None:
    log.info("seed.start")
    async with get_session() as session:
        # ── Builders ──────────────────────────────────────────────────────
        builder_map: dict[str, Builder] = {}
        for b_data in BUILDERS:
            existing = (await session.execute(
                select(Builder).where(Builder.slug == b_data["slug"])
            )).scalar_one_or_none()
            if existing:
                builder_map[b_data["slug"]] = existing
                log.info("seed.builder_exists", slug=b_data["slug"])
                continue
            builder = Builder(**b_data)
            session.add(builder)
            await session.flush()
            builder_map[b_data["slug"]] = builder
            log.info("seed.builder_created", slug=b_data["slug"])

        # ── Amenities ─────────────────────────────────────────────────────
        amenity_map: dict[str, Amenity] = {}
        for name, category in AMENITIES_MASTER:
            existing = (await session.execute(
                select(Amenity).where(Amenity.name == name)
            )).scalar_one_or_none()
            if existing:
                amenity_map[name] = existing
                continue
            amenity = Amenity(name=name, category=category)
            session.add(amenity)
            await session.flush()
            amenity_map[name] = amenity

        log.info("seed.amenities_ready", count=len(amenity_map))

        # ── Projects ───────────────────────────────────────────────────────
        for p_data in PROJECTS:
            existing = (await session.execute(
                select(Project).where(Project.slug == p_data["slug"])
            )).scalar_one_or_none()
            if existing:
                log.info("seed.project_exists", slug=p_data["slug"])
                project = existing
            else:
                project = Project(
                    builder_id=builder_map[p_data["builder"]].id,
                    name=p_data["name"],
                    slug=p_data["slug"],
                    city=p_data["city"],
                    locality=p_data["locality"],
                    micro_market=p_data["micro_market"],
                    status=p_data["status"],
                    project_type=p_data["project_type"],
                    possession_date=p_data["possession_date"],
                    rera_number=p_data.get("rera_number"),
                    total_units=p_data["total_units"],
                    description=p_data["description"],
                    website_url=builder_map[p_data["builder"]].website_url,
                )
                session.add(project)
                await session.flush()
                log.info("seed.project_created", name=p_data["name"])

                # Units
                for unit_type, beds, baths, sba, price in p_data["units"]:
                    carpet = round(sba * 0.70)
                    bua    = round(sba * 0.85)
                    psqft  = round(price / sba)
                    unit = Unit(
                        project_id=project.id,
                        unit_type=unit_type,
                        bedrooms=beds,
                        bathrooms=baths,
                        carpet_area_sqft=Decimal(str(carpet)),
                        built_up_area_sqft=Decimal(str(bua)),
                        super_built_up_area_sqft=Decimal(str(sba)),
                        total_price=Decimal(str(price)),
                        price_per_sqft=Decimal(str(psqft)),
                        is_available=True,
                    )
                    session.add(unit)

                # Amenities
                for amenity_name in p_data["amenity_names"]:
                    if amenity_name in amenity_map:
                        pa = ProjectAmenity(
                            project_id=project.id,
                            amenity_id=amenity_map[amenity_name].id,
                        )
                        session.add(pa)

            # Price history — 6 monthly snapshots
            for i in range(6):
                recorded_at = datetime.now(timezone.utc) - timedelta(days=30 * (5 - i))
                # Deterministic trend: +0.8% per month compounded
                growth = (1.008) ** i
                for unit_type, _, _, sba, base_price in p_data["units"]:
                    psqft = round((base_price / sba) / growth * (0.94 + 0.008 * i))
                    ph = PriceHistory(
                        project_id=project.id,
                        unit_type=unit_type,
                        avg_price_per_sqft=Decimal(str(psqft)),
                        recorded_at=recorded_at,
                    )
                    session.add(ph)

        # ── Micro-market scores ────────────────────────────────────────────
        for ms_data in MARKET_SCORES:
            existing = (await session.execute(
                select(MicroMarketScore).where(
                    MicroMarketScore.micro_market == ms_data["micro_market"]
                )
            )).scalar_one_or_none()
            if existing:
                continue
            d  = ms_data["demand"]
            s  = ms_data["supply"]
            i  = ms_data["infra"]
            mo = ms_data["momentum"]
            composite = round(d * 0.30 + s * 0.20 + i * 0.30 + mo * 0.20, 2)
            score = MicroMarketScore(
                city="Bengaluru",
                micro_market=ms_data["micro_market"],
                demand_score=Decimal(str(d)),
                supply_score=Decimal(str(s)),
                price_momentum=Decimal(str(mo)),
                infrastructure_score=Decimal(str(i)),
                composite_score=Decimal(str(composite)),
                computed_at=datetime.now(timezone.utc),
            )
            session.add(score)
            log.info("seed.market_score", market=ms_data["micro_market"], composite=composite)

        await session.commit()
        log.info("seed.complete", projects=len(PROJECTS))


if __name__ == "__main__":
    asyncio.run(seed())

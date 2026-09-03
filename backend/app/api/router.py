"""Aggregate all API routers under the /api prefix."""

from fastapi import APIRouter

from app.api.routes.ads import router as ads_router
from app.api.routes.calculator import router as calc_router
from app.api.routes.chat import router as chat_router
from app.api.routes.market import router as market_router
from app.api.routes.projects import router as projects_router
from app.api.routes.scrape import router as scrape_router

api_router = APIRouter(prefix="/api")

api_router.include_router(projects_router)
api_router.include_router(chat_router)
api_router.include_router(market_router)
api_router.include_router(calc_router)
api_router.include_router(ads_router)
api_router.include_router(scrape_router)

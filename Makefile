.PHONY: up down build logs shell db-shell init-db seed scrape scrape-brigade scrape-prestige bot bot-logs bot-stop clean

# ── Docker lifecycle ──────────────────────────────────────────────────────────
up:
	docker compose up -d db redis backend

down:
	docker compose down

build:
	docker compose build

logs:
	docker compose logs -f backend

# ── Database ──────────────────────────────────────────────────────────────────
init-db:
	docker compose exec backend python scripts/init_db.py

db-shell:
	docker compose exec db psql -U rei_user -d rei_db

seed:
	docker compose exec backend python scripts/seed_demo.py

# ── Scrapers ──────────────────────────────────────────────────────────────────
scrape:
	docker compose --profile scraper run --rm scraper

scrape-brigade:
	docker compose run --rm backend python -m app.scrapers.runner --builders brigade

scrape-prestige:
	docker compose run --rm backend python -m app.scrapers.runner --builders prestige

# ── Telegram Bot ──────────────────────────────────────────────────────────────
bot:
	docker compose --profile bot up -d telegram-bot

bot-logs:
	docker compose logs -f telegram-bot

bot-stop:
	docker compose stop telegram-bot

bot-local:
	cd backend && python -m app.bot.bot

# ── Local dev (without Docker) ─────────────────────────────────────────────────
install:
	cd backend && pip install -r requirements.txt && playwright install chromium

dev:
	cd backend && uvicorn app.main:app --reload --port 8000

# ── Housekeeping ──────────────────────────────────────────────────────────────
shell:
	docker compose exec backend bash

clean:
	docker compose down -v
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null; true
	find . -name "*.pyc" -delete 2>/dev/null; true

# ── First-run convenience ─────────────────────────────────────────────────────
bootstrap: build up
	@echo "Waiting 5s for DB to settle..."
	@sleep 5
	$(MAKE) init-db
	$(MAKE) seed
	@echo "✓ Stack up with demo data. Open http://localhost to view the app."

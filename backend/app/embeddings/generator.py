"""Embedding generation via OpenRouter (OpenAI-compatible embeddings endpoint).

Handles:
  - Async batch API calls (up to 20 chunks per request)
  - Automatic retry with exponential back-off
  - Graceful skip when OPENROUTER_API_KEY is absent
  - Dimension validation against the expected 1536-dim model

If the key is missing, generate_embeddings() returns an empty list and
logs a warning. Hybrid search falls back to SQL-only in that case.
"""

from __future__ import annotations

from typing import Optional

import structlog
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from app.config import get_settings

log = structlog.get_logger(__name__)

BATCH_SIZE = 20
EXPECTED_DIMS = 1536


async def generate_embeddings(
    texts: list[str],
) -> list[list[float]]:
    """Generate embeddings for a list of text strings via OpenRouter.

    Returns a list of float vectors in the same order as input.
    Returns an empty list if OPENROUTER_API_KEY is unavailable.
    """
    settings = get_settings()
    if not settings.openrouter_api_key:
        log.warning(
            "embeddings.no_key",
            hint="Set OPENROUTER_API_KEY in .env to enable embedding generation.",
        )
        return []

    if not texts:
        return []

    log.info("embeddings.generating", count=len(texts), model=settings.embedding_model)

    all_embeddings: list[list[float]] = []
    for i in range(0, len(texts), BATCH_SIZE):
        batch = texts[i : i + BATCH_SIZE]
        batch_embeddings = await _embed_batch(
            batch,
            settings.openrouter_api_key,
            settings.openrouter_base_url,
            settings.embedding_model,
        )
        all_embeddings.extend(batch_embeddings)

    log.info("embeddings.done", total=len(all_embeddings))
    return all_embeddings


@retry(
    stop=stop_after_attempt(4),
    wait=wait_exponential(multiplier=1, min=2, max=30),
    retry=retry_if_exception_type(Exception),
    reraise=True,
)
async def _embed_batch(
    texts: list[str],
    api_key: str,
    base_url: str,
    model: str,
) -> list[list[float]]:
    """Call embeddings API for a single batch. Retries on transient errors."""
    from openai import AsyncOpenAI

    client = AsyncOpenAI(api_key=api_key, base_url=base_url)

    cleaned = [t.replace("\n", " ").strip() for t in texts]

    response = await client.embeddings.create(
        model=model,
        input=cleaned,
        dimensions=EXPECTED_DIMS,
    )

    vectors = [item.embedding for item in sorted(response.data, key=lambda x: x.index)]

    for vec in vectors:
        if len(vec) != EXPECTED_DIMS:
            raise ValueError(
                f"Expected {EXPECTED_DIMS}-dim embedding, got {len(vec)}"
            )

    return vectors


async def embed_single(text: str) -> Optional[list[float]]:
    """Convenience wrapper for single-text embedding (query-time retrieval)."""
    results = await generate_embeddings([text])
    return results[0] if results else None

"""Schemas for chat / agent endpoints."""

from __future__ import annotations

from typing import Optional
from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=1000)
    conversation_id: str = Field(default="default", max_length=100)
    history: list[dict] = Field(default_factory=list)


class SourceCitation(BaseModel):
    id: Optional[int] = None
    name: str


class ChatResponse(BaseModel):
    response: str
    intent: str
    sources: list[SourceCitation] = []
    conversation_id: str


class AdCopyRequest(BaseModel):
    project_id: int
    ad_types: list[str] = Field(
        default=["instagram_caption", "google_ads_headline", "whatsapp_broadcast", "property_listing_title"]
    )


class AdCopyResponse(BaseModel):
    project_id: int
    project_name: str
    instagram_caption: Optional[str] = None
    google_ads_headline: Optional[str] = None
    whatsapp_broadcast: Optional[str] = None
    property_listing_title: Optional[str] = None

import hashlib
import ipaddress
import socket
from datetime import datetime, timezone
from urllib.parse import urlparse

import feedparser
import httpx
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field, HttpUrl
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models import Source, SourceArticle

router = APIRouter(prefix="/sources", tags=["sources"])


class SourceCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    feed_url: HttpUrl
    publisher: str | None = Field(default=None, max_length=200)
    language: str = Field(default="en", min_length=2, max_length=12)
    category: str | None = Field(default=None, max_length=80)
    enabled: bool = True
    polling_interval_minutes: int = Field(default=30, ge=5, le=1440)


class SourceUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    publisher: str | None = Field(default=None, max_length=200)
    language: str | None = Field(default=None, min_length=2, max_length=12)
    category: str | None = Field(default=None, max_length=80)
    enabled: bool | None = None
    polling_interval_minutes: int | None = Field(default=None, ge=5, le=1440)


class SourceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    feed_url: str
    publisher: str | None
    language: str
    category: str | None
    enabled: bool
    polling_interval_minutes: int
    last_fetched_at: datetime | None
    last_success_at: datetime | None
    last_error: str | None
    created_at: datetime


class RefreshOut(BaseModel):
    source_id: int
    fetched: int
    added: int
    skipped: int
    status: str
    message: str | None = None


def _assert_public_feed_url(value: str) -> None:
    parsed = urlparse(value)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise HTTPException(422, "Feed URL must use HTTP or HTTPS")
    try:
        addresses = {item[4][0] for item in socket.getaddrinfo(parsed.hostname, parsed.port or (443 if parsed.scheme == "https" else 80))}
        if not addresses:
            raise ValueError("No DNS addresses")
        if any(not ipaddress.ip_address(address).is_global for address in addresses):
            raise ValueError("Non-public address")
    except (OSError, ValueError):
        raise HTTPException(422, "Feed URL must resolve to a public IP address")


def _source_or_404(db: Session, source_id: int) -> Source:
    source = db.get(Source, source_id)
    if source is None:
        raise HTTPException(404, "Source not found")
    return source


@router.get("", response_model=list[SourceOut])
def list_sources(db: Session = Depends(get_db)):
    return db.scalars(select(Source).order_by(Source.name)).all()


@router.post("", response_model=SourceOut, status_code=status.HTTP_201_CREATED)
def create_source(payload: SourceCreate, db: Session = Depends(get_db)):
    url = str(payload.feed_url)
    _assert_public_feed_url(url)
    if db.scalar(select(Source.id).where(Source.feed_url == url)):
        raise HTTPException(409, "This feed URL is already configured")
    source = Source(**payload.model_dump(exclude={"feed_url"}), feed_url=url)
    db.add(source)
    db.commit()
    db.refresh(source)
    return source


@router.patch("/{source_id}", response_model=SourceOut)
def update_source(source_id: int, payload: SourceUpdate, db: Session = Depends(get_db)):
    source = _source_or_404(db, source_id)
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(source, key, value)
    db.commit()
    db.refresh(source)
    return source


@router.delete("/{source_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_source(source_id: int, db: Session = Depends(get_db)):
    source = _source_or_404(db, source_id)
    db.delete(source)
    db.commit()


@router.post("/{source_id}/refresh", response_model=RefreshOut)
def refresh_source(source_id: int, db: Session = Depends(get_db)):
    source = _source_or_404(db, source_id)
    if not source.enabled:
        raise HTTPException(409, "Enable this source before refreshing it")
    _assert_public_feed_url(source.feed_url)
    now = datetime.now(timezone.utc)
    source.last_fetched_at = now
    try:
        with httpx.Client(timeout=12.0, follow_redirects=False, headers={"User-Agent": "TheDailyObstruction/0.1 (+RSS reader)"}) as client:
            response = client.get(source.feed_url)
            response.raise_for_status()
        parsed = feedparser.parse(response.content)
        if parsed.bozo and not parsed.entries:
            raise ValueError("The response could not be parsed as a valid RSS or Atom feed")
        added = skipped = 0
        for entry in parsed.entries[:500]:
            link = entry.get("link")
            title = (entry.get("title") or "").strip()
            if not link or not title:
                skipped += 1
                continue
            exists = db.scalar(select(SourceArticle.id).where(SourceArticle.source_id == source.id, SourceArticle.canonical_url == link))
            if exists:
                skipped += 1
                continue
            published = None
            parsed_date = entry.get("published_parsed") or entry.get("updated_parsed")
            if parsed_date:
                import calendar
                published = datetime.fromtimestamp(calendar.timegm(parsed_date), tz=timezone.utc)
            summary = entry.get("summary") or entry.get("description")
            raw = f"{title}\\n{summary or ''}\\n{link}".encode("utf-8")
            db.add(SourceArticle(source_id=source.id, title=title[:1000], canonical_url=link[:2048], author=entry.get("author"), summary=summary, published_at=published, content_hash=hashlib.sha256(raw).hexdigest()))
            added += 1
        source.last_success_at = now
        source.last_error = None
        db.commit()
        return RefreshOut(source_id=source.id, fetched=len(parsed.entries), added=added, skipped=skipped, status="ok")
    except (httpx.HTTPError, ValueError) as exc:
        db.rollback()
        source = _source_or_404(db, source_id)
        source.last_fetched_at = now
        source.last_error = str(exc)[:1000]
        db.commit()
        return RefreshOut(source_id=source.id, fetched=0, added=0, skipped=0, status="error", message=source.last_error)


@router.get("/{source_id}/articles")
def list_source_articles(source_id: int, limit: int = 50, db: Session = Depends(get_db)):
    source = _source_or_404(db, source_id)
    limit = min(max(limit, 1), 200)
    articles = db.scalars(select(SourceArticle).where(SourceArticle.source_id == source.id).order_by(SourceArticle.published_at.desc().nullslast(), SourceArticle.id.desc()).limit(limit)).all()
    return [{"id": item.id, "title": item.title, "url": item.canonical_url, "author": item.author, "summary": item.summary, "published_at": item.published_at, "fetched_at": item.fetched_at} for item in articles]

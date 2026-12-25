import hashlib
import ipaddress
import re
import socket
from datetime import datetime, timezone
from urllib.parse import urlparse

import feedparser
import httpx
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, ValidationError, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models import FilteringRule, Source, SourceArticle, SourceArticleChangeEvent

router = APIRouter(prefix="/sources", tags=["sources"])
rules_router = APIRouter(prefix="/filtering-rules", tags=["filtering"])


class SourceCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    feed_url: HttpUrl
    publisher: str | None = Field(default=None, max_length=200)
    language: str = Field(default="en", min_length=2, max_length=12)
    category: str | None = Field(default=None, max_length=80)
    enabled: bool = True
    polling_interval_minutes: int = Field(default=30, ge=5, le=1440)


class BulkSourceImport(BaseModel):
    items: list[dict] = Field(min_length=1, max_length=200)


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
    updated: int = 0
    status: str
    message: str | None = None


class RuleCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    scope: str = "global"
    source_id: int | None = None
    action: str
    match_type: str = "keyword"
    field: str = "both"
    value: str = Field(min_length=1, max_length=200)
    enabled: bool = True

    @model_validator(mode="after")
    def validate_rule(self):
        if self.scope not in {"global", "source"}:
            raise ValueError("scope must be global or source")
        if self.scope == "source" and self.source_id is None:
            raise ValueError("source-specific rules require a source_id")
        if self.scope == "global" and self.source_id is not None:
            raise ValueError("global rules cannot have a source_id")
        if self.action not in {"include", "exclude"}:
            raise ValueError("action must be include or exclude")
        if self.match_type not in {"keyword", "phrase"}:
            raise ValueError("match_type must be keyword or phrase")
        if self.field not in {"title", "summary", "both"}:
            raise ValueError("field must be title, summary or both")
        return self


class RuleUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    scope: str | None = None
    source_id: int | None = None
    action: str | None = None
    match_type: str | None = None
    field: str | None = None
    value: str | None = Field(default=None, min_length=1, max_length=200)
    enabled: bool | None = None


class RuleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    scope: str
    source_id: int | None
    action: str
    match_type: str
    field: str
    value: str
    enabled: bool
    created_at: datetime


def _assert_public_feed_url(value: str) -> None:
    parsed = urlparse(value)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise HTTPException(422, "Feed URL must use HTTP or HTTPS")
    try:
        addresses = {item[4][0] for item in socket.getaddrinfo(parsed.hostname, parsed.port or (443 if parsed.scheme == "https" else 80))}
        if not addresses or any(not ipaddress.ip_address(address).is_global for address in addresses):
            raise ValueError("Non-public address")
    except (OSError, ValueError):
        raise HTTPException(422, "Feed URL must resolve to a public IP address")


def _source_or_404(db: Session, source_id: int) -> Source:
    source = db.get(Source, source_id)
    if source is None:
        raise HTTPException(404, "Source not found")
    return source


def _rule_or_404(db: Session, rule_id: int) -> FilteringRule:
    rule = db.get(FilteringRule, rule_id)
    if rule is None:
        raise HTTPException(404, "Filtering rule not found")
    return rule


def _rule_matches(rule: FilteringRule, title: str, summary: str | None) -> bool:
    haystacks = {
        "title": title or "",
        "summary": summary or "",
        "both": f"{title or ''} {summary or ''}",
    }
    text = haystacks[rule.field].casefold()
    needle = rule.value.casefold().strip()
    if not needle:
        return False
    if rule.match_type == "phrase":
        return needle in text
    return re.search(r"(?<!\w)" + re.escape(needle) + r"(?!\w)", text) is not None


def evaluate_article(title: str, summary: str | None, source_id: int, rules: list[FilteringRule]) -> tuple[str, list[str]]:
    applicable = [r for r in rules if r.enabled and (r.scope == "global" or (r.scope == "source" and r.source_id == source_id))]
    matched_excludes = [r for r in applicable if r.action == "exclude" and _rule_matches(r, title, summary)]
    matched_includes = [r for r in applicable if r.action == "include" and _rule_matches(r, title, summary)]
    reasons = [f"Excluded by rule '{r.name}' ({r.field} {r.match_type}: {r.value})." for r in matched_excludes]
    if matched_excludes:
        return "excluded", reasons
    include_rules = [r for r in applicable if r.action == "include"]
    if matched_includes:
        return "included", [f"Matched include rule '{r.name}' ({r.field} {r.match_type}: {r.value})." for r in matched_includes]
    if include_rules:
        return "review", ["No include rule matched; retained for conflict discovery and manual review."]
    return "included", ["No filtering rules apply; retained by default."]


def _reevaluate_articles(db: Session) -> None:
    rules = db.scalars(select(FilteringRule).where(FilteringRule.enabled.is_(True))).all()
    articles = db.scalars(select(SourceArticle)).all()
    for article in articles:
        article.filter_status, article.filter_reasons = evaluate_article(article.title, article.summary, article.source_id, rules)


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



@router.post("/bulk")
def bulk_import_sources(payload: BulkSourceImport, db: Session = Depends(get_db)):
    """Import many feeds in one request; invalid feeds do not block valid entries."""
    existing_urls = set(db.scalars(select(Source.feed_url)).all())
    seen_urls: set[str] = set()
    created_ids: list[int] = []
    skipped = 0
    invalid: list[dict] = []
    for index, item in enumerate(payload.items):
        name = str(item.get("name") or item.get("publisher") or f"Feed {index + 1}")[:200]
        raw_url = str(item.get("feed_url") or item.get("url") or "")
        try:
            source_payload = SourceCreate.model_validate({**item, "name": name, "feed_url": raw_url})
            url = str(source_payload.feed_url)
            _assert_public_feed_url(url)
        except (ValidationError, HTTPException, ValueError) as exc:
            reason = exc.detail if isinstance(exc, HTTPException) else str(exc)
            invalid.append({"name": name, "feed_url": raw_url, "reason": str(reason)[:500]})
            continue
        if url in existing_urls or url in seen_urls:
            skipped += 1
            continue
        source = Source(**source_payload.model_dump(exclude={"feed_url"}), feed_url=url)
        db.add(source)
        db.flush()
        created_ids.append(source.id)
        seen_urls.add(url)
    db.commit()
    return {
        "created": len(created_ids),
        "skipped": skipped,
        "invalid_count": len(invalid),
        "invalid": invalid,
        "source_ids": created_ids,
        "message": "New feeds are enabled and will be picked up by the RSS worker.",
    }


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
        rules = db.scalars(select(FilteringRule).where(FilteringRule.enabled.is_(True))).all()
        added = skipped = updated = 0
        for entry in parsed.entries[:500]:
            link = entry.get("link")
            title = (entry.get("title") or "").strip()
            if not link or not title:
                skipped += 1
                continue
            published = None
            parsed_date = entry.get("published_parsed") or entry.get("updated_parsed")
            if parsed_date:
                import calendar
                published = datetime.fromtimestamp(calendar.timegm(parsed_date), tz=timezone.utc)
            summary = entry.get("summary") or entry.get("description")
            author = entry.get("author")
            raw = f"{title}\n{summary or ''}\n{link}".encode("utf-8")
            content_hash = hashlib.sha256(raw).hexdigest()
            article = db.scalar(select(SourceArticle).where(
                SourceArticle.source_id == source.id,
                SourceArticle.canonical_url == link,
            ))
            if article is not None:
                before = {
                    "title": article.title,
                    "summary": article.summary,
                    "author": article.author,
                    "published_at": article.published_at.isoformat() if article.published_at else None,
                }
                after = {
                    "title": title[:1000],
                    "summary": summary,
                    "author": author,
                    "published_at": published.isoformat() if published else None,
                }
                changed_fields = [key for key in before if before[key] != after[key]]
                if not changed_fields:
                    skipped += 1
                    continue
                previous_hash = article.content_hash
                content_changed = any(field in changed_fields for field in ("title", "summary"))
                article.title = title[:1000]
                article.summary = summary
                article.author = author
                article.published_at = published
                article.content_hash = content_hash
                article.fetched_at = now
                article.filter_status, article.filter_reasons = evaluate_article(
                    article.title, article.summary, source.id, rules,
                )
                db.add(SourceArticleChangeEvent(
                    source_article_id=article.id,
                    source_id=source.id,
                    change_type="content_updated" if content_changed else "metadata_updated",
                    changed_fields=changed_fields,
                    before=before,
                    after=after,
                    previous_hash=previous_hash,
                    current_hash=content_hash,
                    detected_at=now,
                ))
                updated += 1
                continue
            filter_status, filter_reasons = evaluate_article(title, summary, source.id, rules)
            db.add(SourceArticle(
                source_id=source.id, title=title[:1000], canonical_url=link[:2048],
                author=author, summary=summary, published_at=published,
                content_hash=content_hash, filter_status=filter_status,
                filter_reasons=filter_reasons,
            ))
            added += 1
        source.last_success_at = now
        source.last_error = None
        db.commit()
        return RefreshOut(source_id=source.id, fetched=len(parsed.entries), added=added, skipped=skipped, updated=updated, status="ok")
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
    return [{"id": item.id, "title": item.title, "url": item.canonical_url, "author": item.author, "summary": item.summary, "published_at": item.published_at, "fetched_at": item.fetched_at, "filter_status": item.filter_status, "filter_reasons": item.filter_reasons} for item in articles]


@rules_router.get("", response_model=list[RuleOut])
def list_rules(db: Session = Depends(get_db)):
    return db.scalars(select(FilteringRule).order_by(FilteringRule.scope, FilteringRule.action, FilteringRule.name)).all()


@rules_router.post("", response_model=RuleOut, status_code=status.HTTP_201_CREATED)
def create_rule(payload: RuleCreate, db: Session = Depends(get_db)):
    if payload.source_id is not None:
        _source_or_404(db, payload.source_id)
    rule = FilteringRule(**payload.model_dump())
    db.add(rule)
    db.flush()
    _reevaluate_articles(db)
    db.commit()
    db.refresh(rule)
    return rule


@rules_router.patch("/{rule_id}", response_model=RuleOut)
def update_rule(rule_id: int, payload: RuleUpdate, db: Session = Depends(get_db)):
    rule = _rule_or_404(db, rule_id)
    updates = payload.model_dump(exclude_unset=True)
    candidate = {**{key: getattr(rule, key) for key in ("scope", "source_id", "action", "match_type", "field")}, **updates}
    if candidate["scope"] not in {"global", "source"} or candidate["action"] not in {"include", "exclude"} or candidate["match_type"] not in {"keyword", "phrase"} or candidate["field"] not in {"title", "summary", "both"}:
        raise HTTPException(422, "Invalid filtering rule configuration")
    if candidate["scope"] == "source":
        if candidate["source_id"] is None:
            raise HTTPException(422, "Source-specific rules require a source_id")
        _source_or_404(db, candidate["source_id"])
    elif candidate["source_id"] is not None:
        raise HTTPException(422, "Global rules cannot have a source_id")
    for key, value in updates.items():
        setattr(rule, key, value)
    _reevaluate_articles(db)
    db.commit()
    db.refresh(rule)
    return rule


@rules_router.delete("/{rule_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_rule(rule_id: int, db: Session = Depends(get_db)):
    rule = _rule_or_404(db, rule_id)
    db.delete(rule)
    db.flush()
    _reevaluate_articles(db)
    db.commit()


@rules_router.post("/reevaluate")
def reevaluate_rules(db: Session = Depends(get_db)):
    _reevaluate_articles(db)
    db.commit()
    return {"status": "ok", "message": "Stored articles have been re-evaluated."}

import logging
import math
import re
from collections import defaultdict
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.models import (Conflict, ConflictArticle, ConflictDevelopment, DevelopmentArticle, Source, SourceArticle)
from app.investigation import enqueue_for_all_editions

router = APIRouter(prefix="/conflicts", tags=["conflicts"])
logger = logging.getLogger("daily_obstruction.conflicts")

_STOP_WORDS = {
    "about", "after", "again", "against", "amid", "among", "also", "and", "are",
    "been", "before", "being", "between", "breaking", "from", "have", "into",
    "just", "more", "most", "over", "said", "says", "that", "their", "there",
    "these", "they", "this", "those", "through", "under", "update", "with",
    "will", "would", "could", "should", "what", "when", "where", "which",
    "while", "who", "whose", "why", "after", "latest", "report", "reports",
    "according", "official", "officials", "new", "news", "live", "video",
}


class ConflictCreate(BaseModel):
    title: str = Field(min_length=3, max_length=300)
    description: str | None = Field(default=None, max_length=5000)
    article_ids: list[int] = Field(default_factory=list, max_length=100)


class ConflictUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=300)
    description: str | None = Field(default=None, max_length=5000)
    status: str | None = None


class DevelopmentCreate(BaseModel):
    title: str = Field(min_length=3, max_length=500)
    summary: str = Field(min_length=3, max_length=5000)
    development_type: str = Field(default="other", pattern="^(event|decision|statement|impact|negotiation|other)$")
    occurred_at: datetime | None = None
    article_ids: list[int] = Field(default_factory=list, max_length=100)
    confidence: float | None = Field(default=None, ge=0, le=1)


class DevelopmentUpdate(BaseModel):
    status: str | None = None
    title: str | None = Field(default=None, min_length=3, max_length=500)
    summary: str | None = Field(default=None, min_length=3, max_length=5000)


def _development_out(item: ConflictDevelopment) -> dict:
    links = sorted(item.article_links, key=lambda link: link.article.published_at.isoformat() if link.article.published_at else "")
    return {
        "id": item.id, "conflict_id": item.conflict_id, "title": item.title,
        "summary": item.summary, "development_type": item.development_type,
        "occurred_at": item.occurred_at, "status": item.status,
        "confidence": item.confidence, "created_at": item.created_at,
        "updated_at": item.updated_at,
        "articles": [{
            "id": link.article.id, "title": link.article.title,
            "url": link.article.canonical_url, "published_at": link.article.published_at,
            "publisher": link.article.source.publisher or link.article.source.name,
        } for link in links],
    }


@router.get("/{conflict_id}/developments")
def list_developments(conflict_id: int, db: Session = Depends(get_db)):
    if db.get(Conflict, conflict_id) is None:
        raise HTTPException(404, "Conflict not found")
    items = db.scalars(
        select(ConflictDevelopment).where(ConflictDevelopment.conflict_id == conflict_id)
        .options(selectinload(ConflictDevelopment.article_links).selectinload(DevelopmentArticle.article).selectinload(SourceArticle.source))
        .order_by(ConflictDevelopment.occurred_at.asc().nullslast(), ConflictDevelopment.created_at.asc())
    ).all()
    return [_development_out(item) for item in items]


@router.post("/{conflict_id}/developments", status_code=status.HTTP_201_CREATED)
def create_development(conflict_id: int, payload: DevelopmentCreate, db: Session = Depends(get_db)):
    if db.get(Conflict, conflict_id) is None:
        raise HTTPException(404, "Conflict not found")
    article_ids = list(dict.fromkeys(payload.article_ids))
    articles = db.scalars(
        select(SourceArticle).join(ConflictArticle, ConflictArticle.article_id == SourceArticle.id)
        .where(ConflictArticle.conflict_id == conflict_id, SourceArticle.id.in_(article_ids))
    ).all() if article_ids else []
    if len(articles) != len(article_ids):
        raise HTTPException(422, "Every linked article must already belong to this conflict")
    item = ConflictDevelopment(
        conflict_id=conflict_id, title=payload.title.strip(), summary=payload.summary.strip(),
        development_type=payload.development_type, occurred_at=payload.occurred_at,
        confidence=payload.confidence, status="proposed",
    )
    db.add(item)
    db.flush()
    for article in articles:
        db.add(DevelopmentArticle(development_id=item.id, article_id=article.id))
    db.commit()
    item = db.scalar(
        select(ConflictDevelopment).where(ConflictDevelopment.id == item.id)
        .options(selectinload(ConflictDevelopment.article_links).selectinload(DevelopmentArticle.article).selectinload(SourceArticle.source))
    )
    return _development_out(item)


@router.patch("/developments/{development_id}")
def update_development(development_id: int, payload: DevelopmentUpdate, db: Session = Depends(get_db)):
    item = db.scalar(
        select(ConflictDevelopment).where(ConflictDevelopment.id == development_id)
        .options(selectinload(ConflictDevelopment.article_links).selectinload(DevelopmentArticle.article).selectinload(SourceArticle.source))
    )
    if item is None:
        raise HTTPException(404, "Development not found")
    updates = payload.model_dump(exclude_unset=True)
    if "status" in updates and updates["status"] not in {"proposed", "confirmed", "rejected"}:
        raise HTTPException(422, "Status must be proposed, confirmed or rejected")
    for key, value in updates.items():
        setattr(item, key, value.strip() if key in {"title", "summary"} and value else value)
    item.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(item)
    return _development_out(item)


def _tokens(article: dict) -> set[str]:
    text = f"{article.get('title') or ''} {(article.get('summary') or '')[:320]}".casefold()
    return {
        token for token in re.findall(r"[a-z0-9][a-z0-9'-]{2,}", text)
        if token not in _STOP_WORDS and not token.isdigit()
    }


def build_candidate_groups(articles: list[dict], threshold: float = 0.30) -> list[dict]:
    """Build transparent, provisional groups using shared article topic terms."""
    if len(articles) < 2:
        return []
    token_sets = [_tokens(article) for article in articles]
    parents = list(range(len(articles)))

    def find(index: int) -> int:
        while parents[index] != index:
            parents[index] = parents[parents[index]]
            index = parents[index]
        return index

    def union(left: int, right: int) -> None:
        a, b = find(left), find(right)
        if a != b:
            parents[b] = a

    edges: dict[tuple[int, int], tuple[float, set[str]]] = {}
    for left in range(len(articles)):
        if not token_sets[left]:
            continue
        for right in range(left + 1, len(articles)):
            shared = token_sets[left] & token_sets[right]
            if len(shared) < 2:
                continue
            score = len(shared) / math.sqrt(len(token_sets[left]) * len(token_sets[right]))
            if score >= threshold:
                edges[(left, right)] = (score, shared)
                union(left, right)

    components: dict[int, list[int]] = defaultdict(list)
    for index in range(len(articles)):
        components[find(index)].append(index)

    groups = []
    for indices in components.values():
        if len(indices) < 2:
            continue
        group_edges = [value for (left, right), value in edges.items() if left in indices and right in indices]
        if not group_edges:
            continue
        terms = sorted(set().union(*(shared for _, shared in group_edges)))[:8]
        groups.append({
            "lead_title": articles[indices[0]]["title"],
            "article_count": len(indices),
            "confidence": round(max(score for score, _ in group_edges), 3),
            "matching_terms": terms,
            "articles": [articles[index] for index in indices],
        })
    groups.sort(key=lambda group: (group["article_count"], group["confidence"]), reverse=True)
    return groups


def auto_discover_conflicts(db: Session, limit: int = 250, provider=None) -> int:
    """Discover new disputes and attach incoming reporting to existing conflicts."""
    from app.investigation import OpenAICompatibleProvider, provider_status

    limit = min(max(limit, 2), 500)
    rows = db.execute(
        select(SourceArticle, Source.name).join(Source, Source.id == SourceArticle.source_id)
        .where(SourceArticle.filter_status != "excluded", ~SourceArticle.conflict_links.any())
        .order_by(SourceArticle.published_at.desc().nullslast(), SourceArticle.id.desc())
        .limit(min(limit, 60))
    ).all()
    if not rows:
        return 0
    articles = [{
        "id": article.id, "title": article.title, "url": article.canonical_url,
        "summary": article.summary, "published_at": article.published_at.isoformat() if article.published_at else None,
        "source_id": article.source_id, "source_name": source_name,
    } for article, source_name in rows]
    existing = db.scalars(
        select(Conflict).where(Conflict.status.in_(["active", "review"]))
        .options(selectinload(Conflict.article_links).selectinload(ConflictArticle.article).selectinload(SourceArticle.source))
        .order_by(Conflict.updated_at.desc()).limit(60)
    ).all()
    existing_index = [{
        "id": conflict.id, "title": conflict.title, "description": conflict.description,
        "articles": [{
            "title": link.article.title, "summary": (link.article.summary or "")[:700],
            "publisher": link.article.source.publisher or link.article.source.name,
        } for link in sorted(conflict.article_links, key=lambda x: x.linked_at, reverse=True)[:8]],
    } for conflict in existing]

    semantic = None
    if provider is not None or provider_status()["configured"]:
        try:
            active_provider = provider or OpenAICompatibleProvider()
            semantic = active_provider.discover_topics({
                "articles": articles, "existing_conflicts": existing_index,
                "rules": [
                    "A conflict is a substantive dispute, confrontation, competing claim, policy struggle or opposing interests—not merely a shared subject.",
                    "Do not group unrelated articles just because they mention the same country, person or broad topic.",
                    "Prefer attaching an article to an existing conflict when it concerns the same underlying event or continuing dispute.",
                    "Return no match when evidence is insufficient. Never invent parties, motives or facts.",
                ],
            })
        except Exception:
            logger.exception("AI semantic discovery failed; leaving unassigned articles for retry")
            return 0

    created_conflicts: list[int] = []
    attached_conflict_ids: set[int] = set()
    if semantic is not None:
        article_by_id = {item["id"]: item for item in articles}
        existing_ids = {item["id"] for item in existing_index}
        for match in semantic.get("matches", []):
            article_ids = list(dict.fromkeys(item for item in match.get("article_ids", []) if item in article_by_id))
            confidence = float(match.get("confidence", 0))
            target_id = match.get("existing_conflict_id")
            if target_id is not None:
                if target_id not in existing_ids or confidence < 0.82:
                    continue
                target = db.get(Conflict, target_id)
                if target is None or target.status not in {"active", "review"}:
                    continue
                added = False
                for article_id in article_ids:
                    if db.scalar(select(ConflictArticle.id).where(ConflictArticle.article_id == article_id)):
                        continue
                    db.add(ConflictArticle(conflict_id=target.id, article_id=article_id,
                                           match_method="ai_existing_match", match_score=confidence))
                    added = True
                if added:
                    target.updated_at = datetime.now(timezone.utc)
                    attached_conflict_ids.add(target.id)
                continue

            source_ids = {article_by_id[item]["source_id"] for item in article_ids}
            if len(article_ids) < 2 or len(source_ids) < 2 or confidence < 0.72:
                continue
            if not match.get("is_genuine_conflict"):
                continue
            title = str(match.get("title") or article_by_id[article_ids[0]]["title"])[:300]
            rationale = str(match.get("rationale") or "")[:2500]
            conflict = Conflict(
                title=title,
                description=("AI-discovered provisional conflict. " + rationale +
                             f" Matched {len(article_ids)} articles from {len(source_ids)} monitored publishers. "
                             "This is an AI discovery suggestion, not a verified finding; review the linked reporting."),
                status="review",
            )
            db.add(conflict)
            db.flush()
            for article_id in article_ids:
                db.add(ConflictArticle(conflict_id=conflict.id, article_id=article_id,
                                       match_method="ai_discovery", match_score=confidence))
            created_conflicts.append(conflict.id)
    else:
        # Transparent fallback when no AI provider is configured.
        for group in build_candidate_groups(articles):
            group_articles = group["articles"]
            source_ids = {article["source_id"] for article in group_articles}
            if len(source_ids) < 2:
                continue
            article_ids = [article["id"] for article in group_articles]
            conflict = Conflict(
                title=group["lead_title"][:300],
                description=("Automatically discovered provisional topic cluster using shared title/summary terms. "
                             f"Shared terms: {', '.join(group['matching_terms'])}. "
                             f"Matched {len(article_ids)} articles from {len(source_ids)} monitored publishers. "
                             "This is a discovery suggestion, not a confirmed conflict; review the linked reporting."),
                status="review",
            )
            db.add(conflict)
            db.flush()
            for article_id in article_ids:
                db.add(ConflictArticle(conflict_id=conflict.id, article_id=article_id,
                                       match_method="auto_candidate", match_score=group["confidence"]))
            created_conflicts.append(conflict.id)

    if not created_conflicts and not attached_conflict_ids:
        return 0
    db.commit()
    for conflict_id in created_conflicts + list(attached_conflict_ids):
        try:
            enqueue_for_all_editions(db, conflict_id)
        except Exception:
            db.rollback()
            logger.exception("Could not queue fresh investigation for conflict_id=%s", conflict_id)
    return len(created_conflicts) + sum(
        1 for link in db.scalars(select(ConflictArticle).where(
            ConflictArticle.conflict_id.in_(attached_conflict_ids),
            ConflictArticle.match_method == "ai_existing_match",
        )).all()
    )


def _conflict_out(conflict: Conflict) -> dict:
    links = sorted(conflict.article_links, key=lambda link: link.linked_at, reverse=True)
    return {
        "id": conflict.id,
        "title": conflict.title,
        "description": conflict.description,
        "status": conflict.status,
        "created_at": conflict.created_at,
        "updated_at": conflict.updated_at,
        "article_count": len(links),
        "source_count": len({link.article.source_id for link in links}),
        "articles": [{
            "id": link.article.id,
            "title": link.article.title,
            "url": link.article.canonical_url,
            "summary": link.article.summary,
            "published_at": link.article.published_at,
            "source_id": link.article.source_id,
            "source_name": link.article.source.name,
            "match_method": link.match_method,
            "match_score": link.match_score,
        } for link in links],
    }


def _get_conflict(db: Session, conflict_id: int) -> Conflict:
    conflict = db.scalar(
        select(Conflict).where(Conflict.id == conflict_id).options(
            selectinload(Conflict.article_links)
            .selectinload(ConflictArticle.article)
            .selectinload(SourceArticle.source)
        )
    )
    if conflict is None:
        raise HTTPException(404, "Conflict not found")
    return conflict


@router.get("/candidates")
def candidate_groups(limit: int = 250, db: Session = Depends(get_db)):
    limit = min(max(limit, 2), 500)
    rows = db.execute(
        select(SourceArticle, Source.name)
        .join(Source, Source.id == SourceArticle.source_id)
        .where(SourceArticle.filter_status != "excluded", ~SourceArticle.conflict_links.any())
        .order_by(SourceArticle.published_at.desc().nullslast(), SourceArticle.id.desc())
        .limit(limit)
    ).all()
    articles = [{
        "id": article.id,
        "title": article.title,
        "url": article.canonical_url,
        "summary": article.summary,
        "published_at": article.published_at,
        "source_id": article.source_id,
        "source_name": source_name,
    } for article, source_name in rows]
    return {"scanned_articles": len(articles), "groups": build_candidate_groups(articles)}


@router.get("")
def list_conflicts(db: Session = Depends(get_db)):
    conflicts = db.scalars(
        select(Conflict).options(
            selectinload(Conflict.article_links)
            .selectinload(ConflictArticle.article)
            .selectinload(SourceArticle.source)
        ).order_by(Conflict.updated_at.desc())
    ).all()
    return [_conflict_out(conflict) for conflict in conflicts]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_conflict(payload: ConflictCreate, db: Session = Depends(get_db)):
    article_ids = list(dict.fromkeys(payload.article_ids))
    articles = db.scalars(select(SourceArticle).where(SourceArticle.id.in_(article_ids))).all() if article_ids else []
    if len(articles) != len(article_ids):
        raise HTTPException(404, "One or more selected articles were not found")
    if any(article.conflict_links for article in articles):
        raise HTTPException(409, "One or more selected articles already belong to a tracked conflict")
    conflict = Conflict(title=payload.title.strip(), description=payload.description, status="active")
    db.add(conflict)
    db.flush()
    for article in articles:
        db.add(ConflictArticle(conflict_id=conflict.id, article_id=article.id, match_method="editor_confirmed"))
    db.commit()
    enqueue_for_all_editions(db, conflict.id)
    return _conflict_out(_get_conflict(db, conflict.id))


@router.patch("/{conflict_id}")
def update_conflict(conflict_id: int, payload: ConflictUpdate, db: Session = Depends(get_db)):
    conflict = _get_conflict(db, conflict_id)
    updates = payload.model_dump(exclude_unset=True)
    if "status" in updates and updates["status"] not in {"active", "review", "closed"}:
        raise HTTPException(422, "Status must be active, review or closed")
    for key, value in updates.items():
        setattr(conflict, key, value.strip() if key == "title" and value else value)
    conflict.updated_at = datetime.now(timezone.utc)
    db.commit()
    enqueue_for_all_editions(db, conflict_id)
    return _conflict_out(_get_conflict(db, conflict_id))


@router.post("/{conflict_id}/articles/{article_id}", status_code=status.HTTP_201_CREATED)
def attach_article(conflict_id: int, article_id: int, db: Session = Depends(get_db)):
    conflict = _get_conflict(db, conflict_id)
    article = db.get(SourceArticle, article_id)
    if article is None:
        raise HTTPException(404, "Article not found")
    if any(link.article_id == article_id for link in conflict.article_links):
        return _conflict_out(conflict)
    if article.conflict_links:
        raise HTTPException(409, "Article is already linked to a tracked conflict; detach it first")
    db.add(ConflictArticle(conflict_id=conflict_id, article_id=article_id, match_method="editor_confirmed"))
    conflict.updated_at = datetime.now(timezone.utc)
    db.commit()
    enqueue_for_all_editions(db, conflict_id)
    return _conflict_out(_get_conflict(db, conflict_id))


@router.delete("/{conflict_id}/articles/{article_id}", status_code=status.HTTP_204_NO_CONTENT)
def detach_article(conflict_id: int, article_id: int, db: Session = Depends(get_db)):
    conflict = _get_conflict(db, conflict_id)
    link = next((item for item in conflict.article_links if item.article_id == article_id), None)
    if link is None:
        raise HTTPException(404, "Article is not linked to this conflict")
    db.delete(link)
    conflict.updated_at = datetime.now(timezone.utc)
    db.commit()


def _coverage_for_conflict(conflict: Conflict, days: int) -> dict:
    """Aggregate monitored article coverage; this is not a newsworthiness score."""
    now = datetime.now(timezone.utc)
    start = now - timedelta(days=days - 1)
    dated = []
    undated = 0
    for link in conflict.article_links:
        published = link.article.published_at
        if published is None:
            undated += 1
            continue
        if published.tzinfo is None:
            published = published.replace(tzinfo=timezone.utc)
        else:
            published = published.astimezone(timezone.utc)
        if start <= published <= now:
            dated.append((published, link.article))
    daily_counts: dict[str, int] = defaultdict(int)
    source_counts: dict[int, dict] = {}
    for published, article in dated:
        daily_counts[published.date().isoformat()] += 1
        entry = source_counts.setdefault(article.source_id, {"source_id": article.source_id, "source_name": article.source.name, "article_count": 0})
        entry["article_count"] += 1
    daily = []
    for offset in range(days):
        day = (start.date() + timedelta(days=offset)).isoformat()
        daily.append({"date": day, "article_count": daily_counts[day]})
    return {
        "conflict_id": conflict.id, "title": conflict.title, "status": conflict.status,
        "window_days": days, "article_count": len(dated), "source_count": len(source_counts),
        "undated_article_count": undated, "daily": daily,
        "sources": sorted(source_counts.values(), key=lambda item: item["article_count"], reverse=True),
    }


@router.get("/coverage/summary")
def coverage_summary(days: int = 30, db: Session = Depends(get_db)):
    """Return monitored-media attention by conflict for a rolling UTC window."""
    if days not in {7, 30, 90, 365}:
        raise HTTPException(422, "days must be one of 7, 30, 90 or 365")
    conflicts = db.scalars(
        select(Conflict).options(
            selectinload(Conflict.article_links)
            .selectinload(ConflictArticle.article)
            .selectinload(SourceArticle.source)
        ).order_by(Conflict.updated_at.desc())
    ).all()
    rows = [_coverage_for_conflict(conflict, days) for conflict in conflicts]
    rows.sort(key=lambda row: (row["article_count"], row["source_count"]), reverse=True)
    return {
        "window_days": days,
        "total_article_count": sum(row["article_count"] for row in rows),
        "total_source_count": len({source["source_id"] for row in rows for source in row["sources"]}),
        "conflict_count": len(rows),
        "conflicts": rows,
    }


@router.get("/{conflict_id}/coverage")
def conflict_coverage(conflict_id: int, days: int = 30, db: Session = Depends(get_db)):
    if days not in {7, 30, 90, 365}:
        raise HTTPException(422, "days must be one of 7, 30, 90 or 365")
    return _coverage_for_conflict(_get_conflict(db, conflict_id), days)

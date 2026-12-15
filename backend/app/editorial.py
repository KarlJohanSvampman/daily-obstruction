from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.models import (
    Conflict, ConflictArticle, ConflictParty, ConflictResearchProfile,
    NewsworthinessAssessment, ResearchEvidence, SourceArticle,
)

router = APIRouter(prefix="/conflicts", tags=["editorial intelligence"])

EVIDENCE_CATEGORIES = {
    "statistics": "Find a reliable baseline statistic that helps explain scale, change over time or local impact.",
    "human_impact": "Document effects on people and communities, including who is affected and what remains unknown.",
    "official": "Locate primary records, official statements or legal documents and compare them with independent accounts.",
    "academic": "Add independent academic or specialist research to test the current explanation.",
    "reporting": "Seek independent reporting and on-the-ground accounts from more than one outlet.",
    "background": "Add historical and explanatory context that helps readers understand how the situation developed.",
}


def build_editorial_brief(conflict, profile, parties, evidence, assessment, articles, days):
    """Build grounded editorial prompts from stored records; never invent facts or statistics."""
    research_fields = [
        ("overview", "Write a concise, sourced explanation of what is happening."),
        ("history", "Establish origins, turning points and relevant prior agreements."),
        ("geographic_context", "Explain the locations, borders, infrastructure and local conditions involved."),
        ("social_context", "Document the political, economic and community context."),
        ("affected_population", "Identify affected groups and add sourced, dated figures where available."),
        ("open_questions", "Record unresolved questions and the evidence needed to answer them."),
    ]
    research_gaps = [
        {"area": key, "task": task}
        for key, task in research_fields
        if not ((getattr(profile, key, None) or "").strip() if profile else False)
    ]
    evidence_categories = {item.category for item in evidence}
    evidence_gaps = [
        {"category": category, "task": task}
        for category, task in EVIDENCE_CATEGORIES.items()
        if category not in evidence_categories
    ]
    perspective_gaps = [
        {"actor": party.name, "task": f"Find a primary source for {party.name}'s stated position and compare it with independent reporting."}
        for party in parties if not (party.position or "").strip()
    ]
    if len(parties) < 2:
        perspective_gaps.append({
            "actor": None,
            "task": "Identify materially distinct parties and affected stakeholder groups; do not assume the dispute is simply two-sided.",
        })

    publishers = sorted({
        article.source.publisher or article.source.name
        for article in articles if article.source
    })
    coverage = {
        "article_count": len(articles),
        "outlet_count": len(publishers),
        "outlets": publishers,
        "window_days": days,
        "undated_articles": sum(1 for article in articles if article.published_at is None),
    }
    score = assessment.score if assessment else None
    if assessment and len(articles) >= 5 and score < 40:
        attention_note = (
            "Possible disproportionate attention in this monitored sample: coverage is substantial "
            "while the latest assessed significance is low. Re-check the assessment and feed breadth "
            "before drawing an editorial conclusion."
        )
    elif assessment and len(articles) <= 2 and score >= 65:
        attention_note = (
            "Possible under-coverage in this monitored sample: assessed significance is high while "
            "coverage is limited. Check feed breadth and publication dates first."
        )
    else:
        attention_note = "The current sample does not establish a strong attention/significance discrepancy."

    story_angles = [
        {
            "label": "The missing context",
            "angle": "Explain what current headlines leave out: history, geography, affected communities and the interests of the parties.",
            "why": "Add information rather than simply repeating the latest headline.",
        },
        {
            "label": "Who benefits, who pays?",
            "angle": "Trace each recorded party's stated goals, incentives, resources and constraints, then compare them with documented consequences.",
            "why": "Make incentives and costs visible without assuming motives that have not been evidenced.",
        },
        {
            "label": "The evidence check",
            "angle": "Separate confirmed facts, attributed claims, estimates and unresolved questions; foreground source limitations.",
            "why": "Avoid flattening conflicting claims into false equivalence or presenting disputed claims as settled fact.",
        },
    ]
    if "statistics" not in evidence_categories:
        story_angles.insert(0, {
            "label": "The numbers behind the story",
            "angle": "Find a reliable baseline statistic that helps readers understand scale, change over time or local impact.",
            "why": "The evidence register has no statistics category yet. Do not publish a number until its source, date and method are checked.",
        })

    return {
        "conflict_id": conflict.id,
        "conflict_title": conflict.title,
        "generated_at": datetime.now(timezone.utc),
        "research_status": profile.research_status if profile else "not_started",
        "coverage": coverage,
        "newsworthiness": {
            "score": score,
            "assessed_at": assessment.assessed_at if assessment else None,
            "evidence_confidence": assessment.evidence_quality if assessment else None,
            "interpretation": attention_note,
            "caveat": "Coverage measures attention in configured feeds, not real-world importance.",
        },
        "research_gaps": research_gaps,
        "evidence_gaps": evidence_gaps,
        "perspective_gaps": perspective_gaps,
        "story_angles": story_angles,
        "evidence_register": [
            {
                "id": item.id, "category": item.category, "claim": item.claim,
                "source_title": item.source_title, "source_url": item.source_url,
                "publisher": item.publisher, "reliability": item.reliability,
                "limitations": item.limitations,
            } for item in evidence
        ],
        "editorial_cautions": [
            "An actor's stated position is not independently verified fact.",
            "Do not infer causation from correlation or a single source.",
            "Label estimates, disputed claims and unknowns explicitly.",
            "A low newsworthiness score does not mean affected people or their experiences are unimportant.",
            "Satire should target institutional priorities, media incentives or official rhetoric—not victims or vulnerable communities.",
        ],
    }


@router.get("/{conflict_id}/editorial-brief")
def get_editorial_brief(
    conflict_id: int,
    days: int = Query(default=30, ge=1, le=365),
    db: Session = Depends(get_db),
):
    conflict = db.get(Conflict, conflict_id)
    if conflict is None:
        raise HTTPException(404, "Conflict not found")
    profile = db.scalar(select(ConflictResearchProfile).where(ConflictResearchProfile.conflict_id == conflict_id))
    parties = db.scalars(
        select(ConflictParty).where(ConflictParty.conflict_id == conflict_id).order_by(ConflictParty.id)
    ).all()
    evidence = db.scalars(
        select(ResearchEvidence).where(ResearchEvidence.conflict_id == conflict_id).order_by(ResearchEvidence.added_at.desc())
    ).all()
    assessment = db.scalar(
        select(NewsworthinessAssessment)
        .where(NewsworthinessAssessment.conflict_id == conflict_id)
        .order_by(NewsworthinessAssessment.assessed_at.desc())
        .limit(1)
    )
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    articles = db.scalars(
        select(SourceArticle)
        .join(ConflictArticle, ConflictArticle.article_id == SourceArticle.id)
        .where(ConflictArticle.conflict_id == conflict_id)
        .where((SourceArticle.published_at.is_(None)) | (SourceArticle.published_at >= cutoff))
        .options(joinedload(SourceArticle.source))
        .order_by(SourceArticle.published_at.desc().nullslast())
    ).all()
    return build_editorial_brief(conflict, profile, parties, evidence, assessment, articles, days)

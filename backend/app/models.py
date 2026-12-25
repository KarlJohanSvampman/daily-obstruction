from datetime import date, datetime, timezone

from sqlalchemy import Boolean, CheckConstraint, Date, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def utcnow():
    return datetime.now(timezone.utc)


class Source(Base):
    __tablename__ = "sources"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    feed_url: Mapped[str] = mapped_column(String(2048), unique=True, nullable=False)
    publisher: Mapped[str | None] = mapped_column(String(200))
    language: Mapped[str] = mapped_column(String(12), default="en", nullable=False)
    category: Mapped[str | None] = mapped_column(String(80))
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    polling_interval_minutes: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    last_fetched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_success_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    articles: Mapped[list["SourceArticle"]] = relationship(back_populates="source", cascade="all, delete-orphan")


class SourceArticle(Base):
    __tablename__ = "source_articles"
    __table_args__ = (UniqueConstraint("source_id", "canonical_url", name="uq_source_article_url"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id", ondelete="CASCADE"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(1000), nullable=False)
    canonical_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    author: Mapped[str | None] = mapped_column(String(300))
    summary: Mapped[str | None] = mapped_column(Text)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    content_hash: Mapped[str | None] = mapped_column(String(64))
    filter_status: Mapped[str] = mapped_column(String(20), default="review", nullable=False)
    filter_reasons: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    source: Mapped[Source] = relationship(back_populates="articles")
    conflict_links: Mapped[list["ConflictArticle"]] = relationship(back_populates="article", cascade="all, delete-orphan")


class FilteringRule(Base):
    __tablename__ = "filtering_rules"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    scope: Mapped[str] = mapped_column(String(12), default="global", nullable=False)
    source_id: Mapped[int | None] = mapped_column(ForeignKey("sources.id", ondelete="CASCADE"), index=True)
    action: Mapped[str] = mapped_column(String(12), nullable=False)
    match_type: Mapped[str] = mapped_column(String(12), default="keyword", nullable=False)
    field: Mapped[str] = mapped_column(String(12), default="both", nullable=False)
    value: Mapped[str] = mapped_column(String(200), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Conflict(Base):
    __tablename__ = "conflicts"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="active", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)
    article_links: Mapped[list["ConflictArticle"]] = relationship(back_populates="conflict", cascade="all, delete-orphan")


class ConflictArticle(Base):
    __tablename__ = "conflict_articles"
    __table_args__ = (UniqueConstraint("article_id", name="uq_conflict_article_single_conflict"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    conflict_id: Mapped[int] = mapped_column(ForeignKey("conflicts.id", ondelete="CASCADE"), nullable=False, index=True)
    article_id: Mapped[int] = mapped_column(ForeignKey("source_articles.id", ondelete="CASCADE"), nullable=False, index=True)
    match_method: Mapped[str] = mapped_column(String(20), default="manual", nullable=False)
    match_score: Mapped[float | None] = mapped_column(nullable=True)
    linked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    conflict: Mapped[Conflict] = relationship(back_populates="article_links")
    article: Mapped[SourceArticle] = relationship(back_populates="conflict_links")


class ConflictDevelopment(Base):
    """A dated, source-linked change in an ongoing conflict."""
    __tablename__ = "conflict_developments"
    __table_args__ = (
        UniqueConstraint("conflict_id", "title", "occurred_at", name="uq_conflict_development_event"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    conflict_id: Mapped[int] = mapped_column(ForeignKey("conflicts.id", ondelete="CASCADE"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    development_type: Mapped[str] = mapped_column(String(30), default="other", nullable=False)
    occurred_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(20), default="proposed", nullable=False)
    confidence: Mapped[float | None] = mapped_column(nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)
    article_links: Mapped[list["DevelopmentArticle"]] = relationship(back_populates="development", cascade="all, delete-orphan")


class DevelopmentArticle(Base):
    __tablename__ = "development_articles"
    __table_args__ = (
        UniqueConstraint("development_id", "article_id", name="uq_development_article"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    development_id: Mapped[int] = mapped_column(ForeignKey("conflict_developments.id", ondelete="CASCADE"), nullable=False, index=True)
    article_id: Mapped[int] = mapped_column(ForeignKey("source_articles.id", ondelete="CASCADE"), nullable=False, index=True)
    development: Mapped[ConflictDevelopment] = relationship(back_populates="article_links")
    article: Mapped[SourceArticle] = relationship()


class ConflictResearchProfile(Base):
    __tablename__ = "conflict_research_profiles"

    id: Mapped[int] = mapped_column(primary_key=True)
    conflict_id: Mapped[int] = mapped_column(ForeignKey("conflicts.id", ondelete="CASCADE"), unique=True, nullable=False, index=True)
    overview: Mapped[str | None] = mapped_column(Text)
    history: Mapped[str | None] = mapped_column(Text)
    geographic_context: Mapped[str | None] = mapped_column(Text)
    social_context: Mapped[str | None] = mapped_column(Text)
    affected_population: Mapped[str | None] = mapped_column(Text)
    open_questions: Mapped[str | None] = mapped_column(Text)
    research_status: Mapped[str] = mapped_column(String(20), default="in_progress", nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class ConflictParty(Base):
    __tablename__ = "conflict_parties"

    id: Mapped[int] = mapped_column(primary_key=True)
    conflict_id: Mapped[int] = mapped_column(ForeignKey("conflicts.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(250), nullable=False)
    party_type: Mapped[str] = mapped_column(String(40), default="organisation", nullable=False)
    role: Mapped[str | None] = mapped_column(Text)
    position: Mapped[str | None] = mapped_column(Text)
    interests: Mapped[str | None] = mapped_column(Text)
    resources_and_constraints: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class ResearchEvidence(Base):
    __tablename__ = "research_evidence"

    id: Mapped[int] = mapped_column(primary_key=True)
    conflict_id: Mapped[int] = mapped_column(ForeignKey("conflicts.id", ondelete="CASCADE"), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(40), default="background", nullable=False)
    claim: Mapped[str] = mapped_column(Text, nullable=False)
    source_title: Mapped[str] = mapped_column(String(500), nullable=False)
    source_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    publisher: Mapped[str | None] = mapped_column(String(250))
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reliability: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    limitations: Mapped[str | None] = mapped_column(Text)
    source_content: Mapped[str | None] = mapped_column(Text)
    retrieved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    content_hash: Mapped[str | None] = mapped_column(String(64))
    content_type: Mapped[str | None] = mapped_column(String(160))
    http_status: Mapped[int | None] = mapped_column(Integer)
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)



class InstitutionalActor(Base):
    """A person or institution whose authority, responsibility or agency is relevant to a conflict."""
    __tablename__ = "institutional_actors"
    __table_args__ = (
        UniqueConstraint("conflict_id", "name", name="uq_conflict_institutional_actor_name"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    conflict_id: Mapped[int] = mapped_column(ForeignKey("conflicts.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(250), nullable=False)
    actor_type: Mapped[str] = mapped_column(String(40), default="organisation", nullable=False)
    role: Mapped[str | None] = mapped_column(Text)
    description: Mapped[str | None] = mapped_column(Text)
    jurisdiction: Mapped[str | None] = mapped_column(String(250))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class AuthorityRelationship(Base):
    """A directed, time-bounded and optionally source-linked relationship between actors."""
    __tablename__ = "authority_relationships"
    __table_args__ = (
        CheckConstraint("source_actor_id != target_actor_id", name="ck_authority_relationship_distinct_actors"),
        CheckConstraint(
            "source_article_id IS NULL OR research_evidence_id IS NULL",
            name="ck_authority_relationship_single_evidence_reference",
        ),
        CheckConstraint(
            "confidence IS NULL OR (confidence >= 0 AND confidence <= 1)",
            name="ck_authority_relationship_confidence_range",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    conflict_id: Mapped[int] = mapped_column(ForeignKey("conflicts.id", ondelete="CASCADE"), nullable=False, index=True)
    source_actor_id: Mapped[int] = mapped_column(ForeignKey("institutional_actors.id", ondelete="CASCADE"), nullable=False, index=True)
    target_actor_id: Mapped[int] = mapped_column(ForeignKey("institutional_actors.id", ondelete="CASCADE"), nullable=False, index=True)
    relationship_type: Mapped[str] = mapped_column(String(50), nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="unknown", nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    legal_basis: Mapped[str | None] = mapped_column(Text)
    jurisdiction: Mapped[str | None] = mapped_column(String(250))
    scope: Mapped[str | None] = mapped_column(Text)
    limitations: Mapped[str | None] = mapped_column(Text)
    confidence: Mapped[float | None] = mapped_column(nullable=True)
    valid_from: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    valid_to: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    source_article_id: Mapped[int | None] = mapped_column(ForeignKey("source_articles.id", ondelete="SET NULL"))
    research_evidence_id: Mapped[int | None] = mapped_column(ForeignKey("research_evidence.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class AgencyConsequenceAssessment(Base):
    """Immutable, source-linked assessment of an actual action and its consequences."""
    __tablename__ = "agency_consequence_assessments"
    __table_args__ = (
        CheckConstraint("source_article_id IS NULL OR research_evidence_id IS NULL", name="ck_agency_assessment_single_source"),
        CheckConstraint("confidence IS NULL OR (confidence >= 0 AND confidence <= 1)", name="ck_agency_assessment_confidence_range"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    conflict_id: Mapped[int] = mapped_column(ForeignKey("conflicts.id", ondelete="CASCADE"), nullable=False, index=True)
    event_status: Mapped[str] = mapped_column(String(30), nullable=False)
    action: Mapped[str] = mapped_column(Text, nullable=False)
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("institutional_actors.id", ondelete="SET NULL"), nullable=True, index=True)
    decision_basis: Mapped[str | None] = mapped_column(Text)
    authority_relationship_id: Mapped[int | None] = mapped_column(ForeignKey("authority_relationships.id", ondelete="SET NULL"), nullable=True)
    what_changed: Mapped[str | None] = mapped_column(Text)
    practical_consequences: Mapped[str | None] = mapped_column(Text)
    affected_parties: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    uncertainty: Mapped[str | None] = mapped_column(Text)
    epistemic_status: Mapped[str] = mapped_column(String(30), default="unknown", nullable=False)
    confidence: Mapped[float | None] = mapped_column(nullable=True)
    source_article_id: Mapped[int | None] = mapped_column(ForeignKey("source_articles.id", ondelete="SET NULL"))
    research_evidence_id: Mapped[int | None] = mapped_column(ForeignKey("research_evidence.id", ondelete="SET NULL"))
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class InstitutionalSourceSync(Base):
    __tablename__ = "institutional_source_syncs"
    __table_args__ = (
        UniqueConstraint("conflict_id", "profile_id", "source_url", name="uq_inst_sync_conflict_profile_url"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    conflict_id: Mapped[int] = mapped_column(ForeignKey("conflicts.id", ondelete="CASCADE"), nullable=False, index=True)
    profile_id: Mapped[int] = mapped_column(ForeignKey("publication_edition_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    source_name: Mapped[str] = mapped_column(String(200), nullable=False)
    source_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    last_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_success_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_content_hash: Mapped[str | None] = mapped_column(String(64))
    last_error: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class NewsworthinessAssessment(Base):
    __tablename__ = "newsworthiness_assessments"

    id: Mapped[int] = mapped_column(primary_key=True)
    conflict_id: Mapped[int] = mapped_column(ForeignKey("conflicts.id", ondelete="CASCADE"), nullable=False, index=True)
    impact: Mapped[int] = mapped_column(Integer, nullable=False)
    scale: Mapped[int] = mapped_column(Integer, nullable=False)
    severity: Mapped[int] = mapped_column(Integer, nullable=False)
    duration: Mapped[int] = mapped_column(Integer, nullable=False)
    proximity: Mapped[int] = mapped_column(Integer, nullable=False)
    public_interest: Mapped[int] = mapped_column(Integer, nullable=False)
    evidence_quality: Mapped[int] = mapped_column(Integer, nullable=False)
    score: Mapped[float] = mapped_column(nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    methodology_version: Mapped[str] = mapped_column(String(40), default="m40-v1", nullable=False)
    agency_assessment_ids: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    methodology_snapshot: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    reassessment_of_id: Mapped[int | None] = mapped_column(ForeignKey("newsworthiness_assessments.id", ondelete="SET NULL"), nullable=True, index=True)
    reassessment_reason: Mapped[str | None] = mapped_column(Text)
    assessed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Story(Base):
    __tablename__ = "stories"
    id: Mapped[int] = mapped_column(primary_key=True)
    conflict_id: Mapped[int] = mapped_column(ForeignKey("conflicts.id", ondelete="CASCADE"), nullable=False, index=True)
    headline: Mapped[str] = mapped_column(String(500), nullable=False)
    dek: Mapped[str | None] = mapped_column(Text)
    editorial_angle: Mapped[str | None] = mapped_column(Text)
    body_markdown: Mapped[str] = mapped_column(Text, default="", nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="draft", nullable=False, index=True)
    author_name: Mapped[str | None] = mapped_column(String(200))
    reviewer_name: Mapped[str | None] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class StorySource(Base):
    __tablename__ = "story_sources"
    __table_args__ = (CheckConstraint(
        "(source_article_id IS NOT NULL AND research_evidence_id IS NULL) OR "
        "(source_article_id IS NULL AND research_evidence_id IS NOT NULL)",
        name="ck_story_source_exactly_one_reference",
    ),)
    id: Mapped[int] = mapped_column(primary_key=True)
    story_id: Mapped[int] = mapped_column(ForeignKey("stories.id", ondelete="CASCADE"), nullable=False, index=True)
    source_article_id: Mapped[int | None] = mapped_column(ForeignKey("source_articles.id", ondelete="SET NULL"))
    research_evidence_id: Mapped[int | None] = mapped_column(ForeignKey("research_evidence.id", ondelete="SET NULL"))
    source_label: Mapped[str] = mapped_column(String(500), nullable=False)
    source_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    publisher: Mapped[str | None] = mapped_column(String(250))
    usage_type: Mapped[str] = mapped_column(String(20), default="context", nullable=False)
    note: Mapped[str | None] = mapped_column(Text)
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class StoryRevision(Base):
    __tablename__ = "story_revisions"
    __table_args__ = (UniqueConstraint("story_id", "revision_number", name="uq_story_revision_number"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    story_id: Mapped[int] = mapped_column(ForeignKey("stories.id", ondelete="CASCADE"), nullable=False, index=True)
    revision_number: Mapped[int] = mapped_column(Integer, nullable=False)
    snapshot: Mapped[dict] = mapped_column(JSON, nullable=False)
    changed_by: Mapped[str | None] = mapped_column(String(200))
    change_note: Mapped[str | None] = mapped_column(String(1000))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Edition(Base):
    __tablename__ = "editions"
    __table_args__ = (UniqueConstraint("edition_type", "period_start", name="uq_edition_type_period_start"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    edition_type: Mapped[str] = mapped_column(String(12), nullable=False, index=True)
    period_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    period_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    content: Mapped[dict] = mapped_column(JSON, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="draft", nullable=False, index=True)
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class WorkerHeartbeat(Base):
    __tablename__ = "worker_heartbeats"

    id: Mapped[int] = mapped_column(primary_key=True)
    worker_name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_success_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(Text)
    cycle_duration_seconds: Mapped[float | None] = mapped_column(nullable=True)
    metrics: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

 
class PublicationEditionProfile(Base):
    __tablename__ = "publication_edition_profiles"
    id: Mapped[int] = mapped_column(primary_key=True)
    country_code: Mapped[str] = mapped_column(String(2), nullable=False, index=True)
    country_name: Mapped[str] = mapped_column(String(120), nullable=False)
    language_code: Mapped[str] = mapped_column(String(20), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    slug: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    timezone: Mapped[str] = mapped_column(String(80), default="Europe/Stockholm", nullable=False)
    institution_sources: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class InvestigationJob(Base):
    __tablename__ = "investigation_jobs"
    __table_args__ = (
        UniqueConstraint("conflict_id", "profile_id", "request_hash", name="uq_investigation_request"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    conflict_id: Mapped[int] = mapped_column(ForeignKey("conflicts.id", ondelete="CASCADE"), nullable=False, index=True)
    profile_id: Mapped[int | None] = mapped_column(ForeignKey("publication_edition_profiles.id", ondelete="SET NULL"), nullable=True, index=True)
    request_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="queued", nullable=False, index=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    input_snapshot: Mapped[dict] = mapped_column(JSON, nullable=False)
    result: Mapped[dict | None] = mapped_column(JSON)
    last_error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class DailyMediaAttentionSnapshot(Base):
    __tablename__ = "daily_media_attention_snapshots"
    __table_args__ = (
        UniqueConstraint("conflict_id", "snapshot_date", name="uq_daily_media_attention_conflict_day"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    conflict_id: Mapped[int] = mapped_column(ForeignKey("conflicts.id", ondelete="CASCADE"), nullable=False, index=True)
    snapshot_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    article_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    unique_outlet_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    repeated_article_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    confirmed_development_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    proposed_development_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class ResearchTaskAttempt(Base):
    """Auditable outcome of one institution-specific primary-source research task."""
    __tablename__ = "research_task_attempts"
    __table_args__ = (UniqueConstraint("job_id", "task_index", "institution_name", name="uq_research_task_attempt_target"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    conflict_id: Mapped[int] = mapped_column(ForeignKey("conflicts.id", ondelete="CASCADE"), nullable=False, index=True)
    job_id: Mapped[int] = mapped_column(ForeignKey("investigation_jobs.id", ondelete="CASCADE"), nullable=False, index=True)
    profile_id: Mapped[int | None] = mapped_column(ForeignKey("publication_edition_profiles.id", ondelete="SET NULL"), nullable=True, index=True)
    task_index: Mapped[int] = mapped_column(Integer, nullable=False)
    question: Mapped[str] = mapped_column(Text, nullable=False)
    why_it_matters: Mapped[str | None] = mapped_column(Text)
    source_type: Mapped[str] = mapped_column(String(40), default="other", nullable=False)
    search_terms: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    institution_name: Mapped[str | None] = mapped_column(String(200))
    source_url: Mapped[str | None] = mapped_column(String(2048))
    status: Mapped[str] = mapped_column(String(40), nullable=False)
    evidence_id: Mapped[int | None] = mapped_column(ForeignKey("research_evidence.id", ondelete="SET NULL"), nullable=True)
    details: Mapped[str | None] = mapped_column(Text)
    attempted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class SourceArticleChangeEvent(Base):
    """Auditable record of a material change observed in an existing feed item."""
    __tablename__ = "source_article_change_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    source_article_id: Mapped[int] = mapped_column(
        ForeignKey("source_articles.id", ondelete="CASCADE"), nullable=False, index=True,
    )
    source_id: Mapped[int] = mapped_column(
        ForeignKey("sources.id", ondelete="CASCADE"), nullable=False, index=True,
    )
    change_type: Mapped[str] = mapped_column(String(30), nullable=False)
    changed_fields: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    before: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    after: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    previous_hash: Mapped[str | None] = mapped_column(String(64))
    current_hash: Mapped[str | None] = mapped_column(String(64))
    detected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False, index=True,
    )
    investigation_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    investigation_conflict_ids: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    development_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    development_conflict_ids: Mapped[list] = mapped_column(JSON, default=list, nullable=False)

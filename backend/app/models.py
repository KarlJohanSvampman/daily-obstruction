from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, JSON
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

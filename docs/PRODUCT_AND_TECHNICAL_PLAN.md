# Product and technical plan

## Purpose
The Daily Obstruction monitors real-world reporting, filters and classifies coverage, identifies conflicts involving at least two parties with potentially competing interests, researches parties and stakes, and compares evidence-based newsworthiness assessments with measured media attention.

Its purpose is to examine proportionality, context, neglected information and the opportunity cost of public attention—not to deny or fabricate events.

## Editorial safeguards
- Clearly identify the publication as AI-assisted editorial analysis.
- Preserve and link original reporting; do not present rewritten headlines as original headlines.
- Attribute claims to the party making them and distinguish claims from independently verified facts.
- Attach citations to factual claims, especially statistics and historical statements.
- Do not infer low importance from absent data. Record confidence and evidence gaps.
- Distinguish article volume, unique outlets, repeated syndication, and genuinely new developments.
- Treat newsworthiness scores as transparent editorial judgements, not objective facts.
- Preserve dated assessments and explain when later evidence changes conclusions.
- Use contextual material because it is relevant and useful, not merely to pad an article.

## Core domain model (target)
- Source: feed URL, publisher, language, category, polling configuration, enabled state.
- SourceArticle: original title, canonical URL, publisher, author, timestamps, extracted text, language, content hash and extraction status.
- Tag: controlled vocabulary plus optional AI-generated tags and provenance.
- FilterRule: include/exclude conditions over keywords, phrases, tags, source, language and boolean groups.
- Conflict: persistent subject joining parties, events, articles and research over time.
- ConflictParty: identity, role, stated position, interests, claimed stakes and evidence.
- ConflictDevelopment: dated event/development; separates actual change from repeated coverage.
- ArticleConflict: association with confidence and rationale; supports an article relating to multiple conflicts.
- ResearchFact: claim/value, unit, geography, time period, source citation, retrieval date, confidence and caveats.
- NewsworthinessAssessment: dated component scores, rationale, confidence and model/version.
- MediaAttentionSnapshot: time window, article count, unique outlet count, repetition indicators and trend.
- EditorialArticle: generated title/body, source references, conflict links, status, assessment snapshot and published time.
- EditorialEdition: daily or weekly report with ranked items and links to prior coverage.
- AuditEvent: traceable record of automated and human actions.

## Scoring
Newsworthiness and media attention are independent dimensions.

A configurable newsworthiness rubric may consider actual consequences, population affected, economic significance, political/social significance, urgency, long-term implications and novelty. Each component needs rationale, supporting evidence and confidence. Unknown values remain unknown; they must not silently become zero.

Media attention is measured from configured feeds: total relevant articles, unique publishers, publication frequency, persistence, coverage growth and repeated/syndicated material. Distinct developments should be counted separately.

An attention discrepancy may be calculated for triage only after normalising both measures to a comparable scale. It is an editorial signal, not proof of media bias or irrelevance.

## Editorial compensation
Lower estimated newsworthiness should increase effort to find relevant, independently useful contextual information about the affected society, sector or policy area. It must not manufacture a connection or disguise unrelated filler as context. High-impact conflicts still need appropriate background and explanation.

## M1 scope
- Monorepo structure and developer documentation.
- FastAPI application with configuration, structured logging and health/readiness endpoints.
- PostgreSQL connection and SQLAlchemy base/session infrastructure.
- Alembic migration setup.
- Redis connectivity/configuration foundation.
- React + TypeScript + Vite admin shell with two-level navigation and dashboard placeholders.
- Docker Compose development environment and Nginx reverse-proxy configuration.
- Environment example, container health checks and basic tests.
- No live RSS crawling, LLM calls, conflict detection or article publishing in M1.

## Later milestones
1. M1 Foundation
2. M2 Sources and RSS ingestion
3. M3 Filtering
4. M4 Conflict identification and article grouping
5. M5 Parties, stakes, history and source-backed research
6. M6 Newsworthiness rubric
7. M7 Media attention and coverage timelines
8. M8 Editorial generation and contextual compensation
9. M9 Editorial review and publishing
10. M10 Daily and weekly editions
11. M11 Public newspaper
12. M12 Evaluation, calibration and operational hardening

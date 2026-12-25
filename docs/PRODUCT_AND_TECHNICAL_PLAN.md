# Product and technical plan

## Purpose
The Daily Obstruction investigates the underlying reality and public significance of stories receiving media attention. It identifies what happened, who actually has authority and responsibility, who can influence outcomes, what constraints apply, what consequences are possible, and what relevant context existing coverage leaves out. It compares independently researched newsworthiness with measured media attention.

Its primary editorial purpose is to help readers understand what they need to know before deciding whether a story deserves public attention—not primarily to fact-check the reporting cycle. It examines proportionality, institutional power, agency, jurisdiction, consequences, neglected information and the opportunity cost of public attention. It does not deny, fabricate or manufacture significance.

## Editorial safeguards
- Clearly identify the publication as AI-assisted editorial analysis.
- Preserve and link original reporting; do not present rewritten headlines as original headlines.
- Attribute claims to the party making them and distinguish claims from independently established facts.
- Investigate formal authority, delegated responsibility, jurisdiction and practical agency separately from informal influence, personal relationships, recommendations and public statements.
- Establish who can make, block, enforce, fund or change a decision, under which legal or contractual basis, and within what limits.
- Treat a claimed or apparent relationship as unestablished until its scope and basis are supported; distinguish not established from disproven and from unknown.
- Investigate the actual decision or development and its practical consequences instead of assuming that a prominent person's involvement constitutes official action.
- Prefer primary sources for institutional powers and procedures, including legislation, regulations, mandates, contracts, procurement records, official appointment procedures and court or regulatory decisions.
- Attach citations to factual claims, especially statistics, legal powers and historical statements.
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

## Authority, responsibility and agency
Every substantive investigation should establish, where relevant:
- **Authority:** who has formal legal, regulatory, contractual or delegated power to act.
- **Responsibility:** who is formally accountable for the decision, service, situation or outcome.
- **Agency:** who can practically initiate, change, prevent, approve, fund, enforce or veto an outcome.
- **Jurisdiction:** which laws, institutions, territories and populations fall within the relevant powers.
- **Constraints:** the legal, procedural, financial, contractual and practical limits on each actor.
- **Consequences:** what the identified action can realistically change and who is affected.

Do not conflate ownership with regulation, regulation with operational control, recommendation with appointment, public statements with decisions, political influence with legal authority, or association with responsibility. Informal influence can matter, but its mechanism and consequences must be demonstrated. A government may have no direct control over a private company while still possessing specific regulatory, legislative, procurement, export-control or funding powers; investigate the actual levers rather than assuming either control or independence.

Record relationships as directed, time-bounded and evidence-linked where possible. A relationship may be established, claimed, disputed, not established or unknown. A finding that authority has not been established is not proof that no authority exists. Missing evidence must remain an explicit research gap, not be converted into a negative finding. Do not infer low newsworthiness from an incomplete investigation.

## Editorial relevance test
Before treating a reported dispute as a consequential development, establish whether an identifiable action, decision, change or credible impending event occurred; who performed it; whether that actor had the authority or practical ability to do so; and what changed as a result. If the apparent premise depends on a relationship or power that is not established, investigate that premise and explain the uncertainty. The system may conclude that the apparent conflict has no demonstrated consequential mechanism, but only with a transparent basis and confidence level.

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


## Editorial intelligence revision (M36 onward)

The editorial workflow is an independent investigation of the underlying story, not a reporting fact-checker with an article-writing add-on. Claim verification remains a supporting tool for evaluating evidence, but the primary work is to discover missing context that materially changes how readers understand the event and its public relevance.

### Required investigation questions
1. What happened or changed, as distinct from what headlines and parties say happened?
2. Who has formal authority, responsibility or jurisdiction?
3. Who has practical agency to make, block, enforce, fund or alter the outcome?
4. What is the legal, contractual, procedural or institutional basis for each claimed relationship?
5. What are the limits on that power, and what can the actor not do?
6. Which relevant facts, parties, interests, incentives, constraints, history and consequences are absent from coverage?
7. What can realistically happen next, and what evidence supports that possibility?
8. What would a reasonably informed reader need to know before judging whether this merits public attention?

### Epistemic and editorial safeguards
- Model authority relationships as directed relationships between identifiable actors, not vague associations.
- Preserve the distinction between formal authority, responsibility, practical agency and informal influence.
- Record relationship status explicitly: established, claimed, disputed, not established or unknown.
- A missing source or unsuccessful search is not proof of absence. "Not established" requires a documented search or evidence basis; otherwise use "unknown".
- Primary sources should be preferred for legal powers, mandates, jurisdiction and official procedures. Secondary sources may identify leads and explain context but should not silently substitute for the underlying authority.
- Every relationship should carry its scope, jurisdiction, limitations, validity period and source provenance where available.
- Do not assume a government controls a private company, or that it has no relevant powers. Test concrete mechanisms such as regulation, legislation, export controls, procurement, licensing, ownership, contracts and subsidies.
- A recommendation, endorsement, public statement or personal intervention is not automatically an official decision. Establish whether it was requested, required, within the actor's responsibilities, binding, acted upon or consequential.
- The system must be able to report that no consequential mechanism has been demonstrated, while keeping uncertainty and research completeness visible.
- Authority findings inform newsworthiness; they do not mechanically determine it. A legally informal action may still have real consequences, and a formal power may be irrelevant to the event under examination.
- Newsworthiness, information quality and media attention remain separate assessments.

### M36–M44 implementation sequence
- **M36 — Authority, Responsibility & Agency data model:** persist conflict-scoped institutional actors and directed, evidence-linked authority relationships, including scope, legal basis, jurisdiction, limitations, confidence, validity and epistemic status. Expose safe CRUD APIs. This milestone establishes structured records; it does not yet claim the AI has automatically researched or verified them.
- **M37 — AI institutional authority investigation:** require the investigation model to identify actors, claimed powers, decision owners, responsibilities, agency, jurisdiction, constraints and material unknowns. Validate all returned references against the investigation snapshot.
- **M38 — Targeted institutional research:** generate and execute research tasks for primary legal and procedural sources, including mandates, statutes, regulations, appointment procedures, contracts, procurement, licensing and regulatory decisions. Record unsuccessful searches and coverage limits. Implemented in PR #52: task types/search terms, configured-source execution and durable task-level outcomes, including unconfigured targets and retrieval failures.
- **M39 — Actual Agency & Consequence assessment:** structure whether an actual action or decision occurred, who acted, the basis and scope of their authority, what changed, practical consequences and remaining uncertainty. Implemented in PR #53 with immutable conflict-scoped records, actor/authority links, evidence provenance and distinct event/epistemic statuses.
- **M40 — Newsworthiness integration:** incorporate the authority and consequence findings into the existing assessment rationale and history without conflating them with information quality or media attention. Version the methodology and preserve old assessment snapshots.
- **M41 — Missing Context & Editorial Relevance article generation:** generate substantive articles that explain the reported narrative, underlying event, who has power, what coverage omits, actual consequences, public relevance and unresolved questions. Do not pad articles with unrelated background.
- **M42 — Editorial authority workspace:** let editors inspect actors, directed relationships, primary-source evidence, jurisdiction, scope, limitations, confidence and open questions alongside the draft.
- **M43 — Evaluation and regression suite:** test formal decisions versus voluntary recommendations; private-company independence versus specific government levers; regulation versus ownership; influence versus authority; announced intentions versus completed action; and insufficient research versus a supported finding of no demonstrated authority.
  - Regression coverage exercises these distinctions at the AI-output validation boundary: recommendation, regulation, influence and appointment remain separate directed relationship types; relationship epistemic statuses remain intact; action status is independent from research completeness; unlinked actors and out-of-snapshot provenance are rejected. API persistence and conflict-scope validation remain covered by `test_authority.py`.
- **M44 — Historical reassessment:** support new methodology assessments alongside immutable historical assessments, with explicit versioning and comparison rather than silently rewriting past conclusions. Implemented in PR #61: reassessments append a new conflict-scoped snapshot, link to the prior assessment, retain the exact methodology definition and agency-evidence IDs, and suppress numeric deltas when methodology snapshots differ.
- **M45 — Editorial draft evaluation:** add a structured, source-scoped self-review for each AI-generated draft covering factual grounding, traceability, attribution, context, perspective coverage, authority/consequences, uncertainty, proportionality and readability. Scores are advisory, incomplete reviews remain unscored, source references are constrained to the draft snapshot, and human editorial approval remains mandatory. Implemented in PR #62.

### M44 scope boundary
M44 adds an explicit reassessment endpoint and immutable methodology snapshots. Existing assessments are retained as historical records; reassessment never updates or replaces them. Each new record stores its methodology version, rubric weights and scales, reason for reassessment, parent assessment and the agency/consequence evidence IDs considered at that time. History exposes parent and chronological comparisons, but only reports score deltas when the methodology snapshots match. This does not claim that scores from different methodologies are directly comparable, and it does not change the existing M40 scoring weights.

### M36 scope boundary
M36 adds the persistent domain model, migration, conflict-scoped API and tests. It does not yet alter AI prompts, automatically infer legal relationships, change the newsworthiness formula, regenerate existing articles or add frontend editing. Those are later milestones and must build on the structured, source-traceable foundation introduced here.


### M38 scope boundary
M38 makes AI-generated research tasks actionable against the edition's configured official-source directory. Each task carries a primary-record type, targeted search terms, institution targets and an editorial reason. Retrieval remains limited to configured HTTPS URLs with DNS pinning, verified TLS, response-size/content-type limits and no redirect following. Every institution-target attempt is persisted with its outcome, evidence link and coverage limitation, including unconfigured institutions, failures, backoff and unchanged/fresh sources. Newly retrieved evidence queues a fresh investigation snapshot; it is not retroactively treated as input to the job that requested it. This milestone does not add open-web discovery or crawl arbitrary URLs; directory expansion and broader source discovery require explicit, separately reviewed capabilities.


### M39 scope boundary
M39 stores source-linked assessments of actions and consequences as immutable records. It distinguishes completed actions from announcements, proposals, attempts, disputed events and unknowns; records the actor, decision basis, changed state, practical consequences, affected parties and uncertainty; and preserves the distinction between an established finding, a claim, a dispute, a documented lack of establishment and an unknown. It does not automatically infer that a formal authority relationship caused an outcome, nor does it alter the newsworthiness score. Evidence must be linked to the same conflict, and missing evidence remains uncertainty rather than a negative finding.


### M40 scope boundary
M40 snapshots methodology version `m40-v1` and the exact agency/consequence assessment IDs considered by each new newsworthiness assessment. Their event status, epistemic status, action, practical consequences and uncertainty inform the assessment rationale. The existing weighted score formula is unchanged; authority evidence does not mechanically increase or reduce a score. Information quality and media attention remain separate. Existing historical assessments are not rewritten.


## M41 — Missing context and editorial relevance

The investigation output now carries a distinct editorial-relevance assessment alongside the article draft. It records the reported narrative, underlying event, action status, responsible actor, consequence mechanism, affected parties, what materially changed, coverage gaps, public relevance, research completeness, confidence and unresolved questions.

Action status is constrained to proposed, announced, initiated, completed, blocked, reversed, ongoing or unknown. Unknown is the safe fallback; incomplete research must not be presented as proof that no consequential mechanism exists. The assessment does not replace the separate newsworthiness score, information-quality assessment or media-attention measures.

The generated article should use these findings to explain what happened, who can act, how consequences arise, what coverage omits and what remains unresolved. It must preserve attribution and source provenance, distinguish a statement or intention from an actual decision, and remain a draft requiring human editorial review. This milestone adds structured editorial reasoning to investigation results; it does not claim that every field is independently verified.


## M45 — Editorial draft evaluation

Each investigation may include a structured AI self-review of its generated article draft. The review examines nine distinct dimensions: factual grounding, source traceability, attribution, context, perspective coverage, authority and consequences, uncertainty handling, proportionality and relevance, and readability. Every dimension needs a 1–5 score and a written rationale. The overall score is calculated only when all nine dimensions are complete; the model cannot supply an overall score directly. Supporting references are restricted to sources actually attached to the draft. Review issues carry severity and source references, and improvement priorities identify concrete editorial work.

The review signal is advisory: low dimension scores or critical issues flag a draft for attention, but do not approve, reject, publish or automatically block a story. Missing or malformed dimensions produce an incomplete, unscored review. A missing review remains explicitly not provided. The evaluation is an AI self-review against the supplied investigation snapshot, not independent fact verification, a legal review, a truth score or a substitute for named human editorial approval. It remains attached to the immutable investigation job result and its article/source snapshot.


## M46 — Editorial improvement loop

An editor can request an improvement pass on an AI-generated draft from its completed investigation. The model receives the prior article and evaluation plus a fresh conflict-scoped evidence snapshot. It is instructed to address concrete low-scoring dimensions, critical/major issues and improvement priorities while preserving sections that do not need changes. It returns a complete revised draft, a structured evaluation, a concise revision summary and the sections changed.

When the improvement identifies institution-specific primary-source research tasks, the system attempts retrieval through the edition's configured institutional source directory. If new evidence is retrieved, it refreshes the evidence snapshot and runs a second improvement pass so the revised draft can use that evidence. Unretrieved tasks remain visible as unresolved priorities; the model must not imply that missing research was completed.

Every accepted improvement appends a new StoryRevision containing the revised content, source register, previous and revised evaluations, score comparison, changed sections and research-enrichment outcome. Earlier revisions remain intact. Numeric score deltas are shown only when both evaluations are complete. Scores remain advisory AI self-reviews, not independent verification or proof of quality.

The improvement endpoint refuses to modify stories that have entered review/publication or whose latest revision indicates human edits. It never approves or publishes a story. Human editorial review remains mandatory.


## M47 — Continuous feed-change monitoring

- Existing RSS ingestion remains the single feed polling pipeline.
- When a previously ingested feed URL reappears with changed title, summary, author or publication metadata, update the current article record and append an immutable before/after change event.
- Distinguish content revisions from metadata-only revisions; do not count a revision as a newly published article or as a new independent outlet.
- Re-evaluate the changed article against current filtering rules.
- Expose recent detected changes with source and linked-conflict context through a read-only monitoring API.
- Surface the number of detected article revisions in worker heartbeat metrics.
- Treat feed revisions as triage signals only. They do not automatically confirm a conflict development, change newsworthiness, trigger publication or bypass human review.
- Preserve the prior values and hashes in the change event so later investigations can reconstruct what the feed showed at detection time.


### M47 follow-up — Change-triggered investigation

- Material title/summary revisions on an article already linked to an active or review conflict queue a fresh investigation snapshot for each enabled national edition (or the generic edition when none are enabled).
- The snapshot uses the current article text and the conflict's existing research/evidence context.
- Queue idempotency continues to use the investigation request hash; repeated processing of the same event cannot create duplicate identical jobs.
- Each content-change event records whether it was checked and which conflicts received a handoff. Metadata-only corrections do not trigger investigation.
- Closed conflicts are not re-investigated automatically. New/unlinked articles remain in the existing discovery path.
- Feed changes remain unverified reporting signals; AI analysis and human editorial review are still required.


### M47 follow-up — Change-triggered development extraction

- Material feed revisions linked to active/review conflicts are prioritized for conflict-development extraction, including revised articles already linked to an earlier timeline item.
- Extraction compares candidates with the existing conflict timeline and links a revised article to an existing development when it is a duplicate; distinct candidates remain `proposed`.
- Persist per-event, per-conflict handoff state. Failed provider calls remain retryable; successful handoffs are not repeated on every worker cycle.
- Extraction is limited to the changed article and its conflict context; ordinary discovery continues to handle previously unlinked articles.
- No AI-generated candidate is automatically confirmed, and feed revisions do not establish that the reported event occurred.

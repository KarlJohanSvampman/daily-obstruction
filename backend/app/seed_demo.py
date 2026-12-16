"""Populate an isolated demo database with clearly fictional editorial examples.

Run only with APP_ENV=demo:
    python -m app.seed_demo
"""
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import SessionLocal
from app.editions import EDITION_TIMEZONE, generate_edition_record
from app.models import (
    Conflict, ConflictArticle, ConflictParty, ConflictResearchProfile, Edition,
    NewsworthinessAssessment, ResearchEvidence, Source, SourceArticle, Story,
    StoryRevision, StorySource,
)

DEMO_SOURCE_MARKER = "DEMO — Civic Ledger"
DEMO_NOTICE = "ILLUSTRATIVE DEMO ONLY — fictional scenario, organisations, people and source links. Not real-world reporting."
UTC = timezone.utc


def _at_local(day: date, hour: int = 10) -> datetime:
    return datetime.combine(day, time(hour=hour), tzinfo=EDITION_TIMEZONE).astimezone(UTC)


def seed_demo_data(db: Session) -> dict[str, int | bool]:
    """Insert a compact but complete public newspaper dataset once per database."""
    marker = db.scalar(select(Source.id).where(Source.name == DEMO_SOURCE_MARKER))
    if marker is not None:
        return {
            "already_seeded": True,
            "sources": db.query(Source).filter(Source.category == "demo").count(),
            "conflicts": db.query(Conflict).count(),
            "articles": db.query(SourceArticle).count(),
            "stories": db.query(Story).filter(Story.status == "published").count(),
            "editions": db.query(Edition).filter(Edition.status == "published").count(),
        }

    today = datetime.now(EDITION_TIMEZONE).date()
    yesterday = today - timedelta(days=1)
    last_week_monday = today - timedelta(days=today.weekday() + 7)

    source_specs = [
        (DEMO_SOURCE_MARKER, "Civic Ledger (demo)", "https://demo.example.test/feeds/civic-ledger.xml"),
        ("DEMO — Metro Observer", "Metro Observer (demo)", "https://demo.example.test/feeds/metro-observer.xml"),
        ("DEMO — Public Records Desk", "Public Records Desk (demo)", "https://demo.example.test/feeds/public-records.xml"),
    ]
    sources = []
    for name, publisher, url in source_specs:
        source = Source(name=name, publisher=publisher, feed_url=url, language="en",
                        category="demo", enabled=False, polling_interval_minutes=1440)
        db.add(source)
        sources.append(source)
    db.flush()

    scenarios = [
        {
            "title": "Northbank cooling-centre pilot",
            "description": "A fictional city pilot deciding whether public buildings should stay open as cooling spaces during heat alerts.",
            "score": 82, "rationale": "Potentially significant public-health consequences, uneven access and a measurable service question. The small sample of monitored coverage is not a measure of the issue's real-world importance.",
            "parties": [
                ("Northbank City Council", "Proposes a limited pilot to manage staffing and energy costs."),
                ("Northbank Residents Network", "Wants reliable access for older residents, outdoor workers and people without home cooling."),
            ],
            "history": "In this fictional scenario, the city previously used ad-hoc opening hours during heat alerts.",
            "social": "Access may differ by income, housing quality, disability and distance from public buildings.",
            "affected": "Residents in poorly insulated housing, older people, outdoor workers and people with health vulnerabilities.",
            "story_headline": "The city has a cooling plan. The hard part is making sure people can actually use it.",
            "dek": "A fictional case study about public services, heat risk and the gap between a policy announcement and practical access.",
            "body": """**DEMO SCENARIO — NOT REAL REPORTING.** All places, organisations, people, figures and source links in this article are invented for product testing.

Northbank's fictional cooling-centre pilot sounds straightforward: keep selected public buildings open during heat alerts. The real policy question is less photogenic than the announcement. Which buildings are reachable, when are they open, and can residents who need them get there?

The council says a limited pilot makes it possible to test staffing and energy costs before expanding the service. The fictional Residents Network argues that a centre which is too far away, closes before evening or cannot accommodate mobility needs is not meaningful access.

The disagreement is not simply about whether cooling spaces are useful. It is about who bears the risk when a public service is designed around the easiest locations and hours.

**What we know in this demo:** the scenario contains competing policy positions, a defined public-service decision and clear evidence gaps. It does not contain real local statistics. A real investigation would need heat-related health data, opening-hour and travel-time analysis, accessibility audits and the council's cost assumptions.

**The obstruction:** a ribbon-cutting photograph is not an access plan. Ask for the map, the hours and the people left outside.""",
        },
        {
            "title": "Harbour night-bus trial",
            "description": "A fictional transport authority weighs a late-night bus route against operating costs and worker access.",
            "score": 67, "rationale": "The decision affects access to work and safety for late-shift passengers, but the scale and duration of the proposed trial remain uncertain.",
            "parties": [
                ("Harbour Transit Authority", "Wants evidence of demand before committing recurring funds."),
                ("Night Workers Forum", "Argues that existing schedules leave shift workers with expensive or unreliable journeys."),
            ],
            "history": "The fictional route was reduced after a temporary timetable review.",
            "social": "People working irregular hours may have fewer transport alternatives and less ability to shift their working day.",
            "affected": "Hospitality, care, logistics and cleaning workers travelling outside normal service hours.",
            "story_headline": "The last bus is a budget line until it is the one you need to get home",
            "dek": "A fictional look at how transport decisions distribute inconvenience, cost and access.",
            "body": """**DEMO SCENARIO — NOT REAL REPORTING.** This is an invented example, not a report about an actual transport authority or city.

The fictional Harbour Transit Authority is considering a night-bus trial. Officials want passenger-demand evidence before making the route permanent. The Night Workers Forum says that waiting for demand to appear can be circular: if the service does not run when shifts end, workers cannot use it.

Both positions raise legitimate questions. A public operator needs to understand costs and ridership. Workers need a timetable that matches the hours they are required to work.

A serious assessment would compare the proposed timetable with shift patterns, missed-connection data, journey costs and the availability of safe alternatives. It would also publish the assumptions used to estimate ridership.

**The obstruction:** measuring demand only among people who can already reach the stop risks mistaking exclusion for lack of interest.""",
        },
        {
            "title": "Old Quay waterfront redevelopment",
            "description": "A fictional planning dispute over public access, flood resilience and commercial redevelopment of a waterfront.",
            "score": 43, "rationale": "The current proposal is localised and still at an early planning stage. Long-term access and flood-resilience implications warrant context, but claims about outcomes remain speculative.",
            "parties": [
                ("Old Quay Development Partnership", "Promotes a mixed-use redevelopment and new public promenade."),
                ("Quay Access Coalition", "Seeks enforceable public access, transparent maintenance terms and flood safeguards."),
            ],
            "history": "The fictional waterfront has been the subject of several incomplete redevelopment proposals.",
            "social": "The distribution of public space, rents, local business opportunities and climate risk may shape who benefits.",
            "affected": "Nearby residents, small businesses, visitors and people using the waterfront as public space.",
            "story_headline": "A shiny waterfront rendering cannot tell you who gets the keys",
            "dek": "A fictional planning dispute where the interesting story is hidden in the access agreement and the flood-risk appendix.",
            "body": """**DEMO SCENARIO — NOT REAL REPORTING.** Old Quay, its organisations and this proposal are fictional.

The Old Quay Development Partnership has released glossy images of a waterfront promenade. The Quay Access Coalition wants the public to read the documents behind the renderings: access rights, maintenance obligations and flood-resilience commitments.

At this stage, neither the promised benefits nor the feared harms should be treated as settled. The planning documents, lease terms, environmental assessments and public-access guarantees would determine what can actually be delivered.

This is a useful reminder that a development image is an illustration, not evidence. The questions worth following are specific: Is access legally protected? Who pays to maintain it? What happens during a flood? Which businesses and residents face disruption?

**The obstruction:** the rendering has excellent lighting. The contract deserves at least as much attention.""",
        },
    ]

    # Three monitored outlets, with coverage spread across the previous full week
    # and yesterday so both public edition types have meaningful, distinct content.
    article_days = [
        [last_week_monday + timedelta(days=1), last_week_monday + timedelta(days=3), yesterday],
        [last_week_monday + timedelta(days=2), last_week_monday + timedelta(days=4), yesterday],
        [last_week_monday + timedelta(days=5), yesterday, yesterday],
    ]
    article_titles = [
        [
            "Council outlines cooling-centre pilot in fictional Northbank",
            "Residents ask for evening access and accessible locations",
            "Northbank pilot faces questions over opening hours",
        ],
        [
            "Harbour night-bus trial returns to committee agenda",
            "Night workers challenge the authority's demand forecast",
            "Transit authority publishes a revised trial timetable",
        ],
        [
            "Old Quay redevelopment images released for public comment",
            "Access coalition asks for binding promenade guarantees",
            "Flood-risk appendix remains central to Old Quay debate",
        ],
    ]
    article_summaries = [
        "Illustrative demo article describing a fictional council proposal and the questions it raises.",
        "Illustrative demo article presenting a fictional stakeholder response and evidence gaps.",
        "Illustrative demo article following the fictional decision and identifying what documents matter next.",
    ]

    conflicts = []
    stories = []
    for index, scenario in enumerate(scenarios):
        conflict = Conflict(title=scenario["title"], description=scenario["description"], status="active")
        db.add(conflict)
        db.flush()
        conflicts.append(conflict)
        db.add(ConflictResearchProfile(
            conflict_id=conflict.id,
            overview=scenario["description"] + " " + DEMO_NOTICE,
            history=scenario["history"], geographic_context="A fictional urban district; no real place is represented.",
            social_context=scenario["social"], affected_population=scenario["affected"],
            open_questions="Which underlying documents, comparable cases and independently collected data could verify the competing claims?",
            research_status="in_progress",
        ))
        for party_name, position in scenario["parties"]:
            db.add(ConflictParty(conflict_id=conflict.id, name=party_name, party_type="organisation",
                                 role="Fictional demo stakeholder", position=position,
                                 interests="Illustrative interests for testing stakeholder mapping.",
                                 resources_and_constraints="Invented for this demo; not a claim about a real organisation."))
        evidence = ResearchEvidence(
            conflict_id=conflict.id, category="background",
            claim="This record is a fictional placeholder demonstrating how a source-backed claim and its limitations are displayed.",
            source_title="Demo evidence register — fictional source",
            source_url=f"https://demo.example.test/evidence/scenario-{index + 1}",
            publisher="The Daily Obstruction demo dataset", reliability=1,
            limitations="Entirely invented demo material. Must not be cited as real-world evidence.",
        )
        db.add(evidence)
        db.flush()

        score = scenario["score"]
        db.add(NewsworthinessAssessment(
            conflict_id=conflict.id, impact=max(1, min(5, round(score / 20))),
            scale=max(1, min(5, round(score / 20))), severity=3, duration=3,
            proximity=3, public_interest=4, evidence_quality=1,
            score=float(score), rationale=scenario["rationale"] + " " + DEMO_NOTICE,
        ))

        linked_articles = []
        for article_index in range(3):
            source = sources[(index + article_index) % len(sources)]
            article = SourceArticle(
                source_id=source.id, title=article_titles[index][article_index],
                canonical_url=f"https://demo.example.test/articles/scenario-{index + 1}-{article_index + 1}",
                summary=article_summaries[article_index] + " " + DEMO_NOTICE,
                published_at=_at_local(article_days[index][article_index], 9 + article_index),
                filter_status="include", filter_reasons=["DEMO SAMPLE — synthetic content"],
            )
            db.add(article)
            db.flush()
            db.add(ConflictArticle(conflict_id=conflict.id, article_id=article.id, match_method="manual"))
            linked_articles.append(article)

        story = Story(
            conflict_id=conflict.id, headline=scenario["story_headline"], dek=scenario["dek"],
            editorial_angle="Explain the stakes, distinguish the parties' positions and identify what evidence is missing.",
            body_markdown=scenario["body"], status="published", author_name="The Daily Obstruction — Demo Desk",
            reviewer_name="Demo editorial review", published_at=_at_local(today, 12 + index),
        )
        db.add(story)
        db.flush()
        stories.append(story)
        db.add_all([
            StorySource(story_id=story.id, source_article_id=linked_articles[0].id,
                        source_label=linked_articles[0].title, source_url=linked_articles[0].canonical_url,
                        publisher="Demo monitored feed", usage_type="attributes",
                        note="Fictional sample article; attribution workflow demonstration."),
            StorySource(story_id=story.id, research_evidence_id=evidence.id,
                        source_label="Demo evidence register — fictional source",
                        source_url=evidence.source_url, publisher=evidence.publisher,
                        usage_type="context", note="Synthetic evidence placeholder; not factual support."),
        ])
        db.add(StoryRevision(
            story_id=story.id, revision_number=1,
            snapshot={"headline": story.headline, "dek": story.dek, "body_markdown": story.body_markdown,
                      "status": "published", "sources": [], "demo": True},
            changed_by="Demo Desk", change_note="Initial published demonstration revision.",
        ))

    db.flush()
    # Generate genuine snapshots through the same service used by the app, then
    # publish them so the public newspaper is populated on first launch.
    for edition_type, period_start in (("daily", yesterday), ("weekly", last_week_monday)):
        edition = generate_edition_record(db, edition_type, period_start)
        edition.status = "published"
        edition.published_at = datetime.now(UTC)
        edition.summary = "DEMO EDITION — " + edition.summary + " All scenarios and source records are fictional."
        db.commit()

    return {
        "already_seeded": False, "sources": len(sources), "conflicts": len(conflicts),
        "articles": len(conflicts) * 3, "stories": len(stories), "editions": 2,
    }


def main() -> None:
    if settings.app_env.lower() != "demo":
        raise SystemExit("Refusing to seed: set APP_ENV=demo. Use a separate demo database.")
    with SessionLocal() as db:
        result = seed_demo_data(db)
    print("Demo dataset ready:")
    for key, value in result.items():
        print(f"  {key}: {value}")


if __name__ == "__main__":
    main()

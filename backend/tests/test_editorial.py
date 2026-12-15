from types import SimpleNamespace

from app.editorial import build_editorial_brief


def test_brief_surfaces_missing_context_and_keeps_coverage_separate_from_significance():
    conflict = SimpleNamespace(id=7, title="River dispute")
    profile = SimpleNamespace(
        overview="A dispute over a river.", history=None, geographic_context=None,
        social_context=None, affected_population=None, open_questions=None,
        research_status="in_progress",
    )
    party = SimpleNamespace(name="Residents", position=None)
    evidence = [SimpleNamespace(
        id=1, category="reporting", claim="Residents object to the plan.",
        source_title="Local report", source_url="https://example.test/report",
        publisher="Local paper", reliability=3, limitations="One interview",
    )]
    assessment = SimpleNamespace(score=25.0, assessed_at=None, evidence_quality=2)
    articles = [
        SimpleNamespace(source=SimpleNamespace(name="Outlet A", publisher="Outlet A"), published_at=None)
        for _ in range(6)
    ]

    brief = build_editorial_brief(conflict, profile, [party], evidence, assessment, articles, 30)

    assert {item["area"] for item in brief["research_gaps"]} == {
        "history", "geographic_context", "social_context", "affected_population", "open_questions"
    }
    assert brief["coverage"]["article_count"] == 6
    assert brief["coverage"]["undated_articles"] == 6
    assert brief["newsworthiness"]["score"] == 25.0
    assert "not real-world importance" in brief["newsworthiness"]["caveat"]
    assert brief["perspective_gaps"]
    assert brief["evidence_register"][0]["source_url"] == "https://example.test/report"
    assert any(angle["label"] == "The numbers behind the story" for angle in brief["story_angles"])


def test_brief_does_not_invent_statistics_or_claims_when_evidence_is_empty():
    conflict = SimpleNamespace(id=1, title="A conflict")
    brief = build_editorial_brief(conflict, None, [], [], None, [], 7)

    assert brief["evidence_register"] == []
    assert brief["newsworthiness"]["score"] is None
    assert brief["coverage"]["article_count"] == 0
    assert brief["research_gaps"]
    assert all("task" in item for item in brief["evidence_gaps"])

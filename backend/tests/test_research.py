from app.research import AssessmentCreate, calculate_newsworthiness_score


def assessment(**overrides):
    values = {
        "impact": 3, "scale": 3, "severity": 3, "duration": 3,
        "proximity": 3, "public_interest": 3, "evidence_quality": 1,
        "rationale": "A test rationale with enough detail.",
    }
    values.update(overrides)
    return AssessmentCreate(**values)


def test_middle_rubric_scores_fifty_regardless_of_evidence_confidence():
    assert calculate_newsworthiness_score(assessment()) == 50.0
    assert calculate_newsworthiness_score(assessment(evidence_quality=5)) == 50.0


def test_minimum_and_maximum_rubric_scores():
    low = assessment(impact=1, scale=1, severity=1, duration=1, proximity=1, public_interest=1)
    high = assessment(impact=5, scale=5, severity=5, duration=5, proximity=5, public_interest=5)
    assert calculate_newsworthiness_score(low) == 0.0
    assert calculate_newsworthiness_score(high) == 100.0


def test_weighted_dimensions_change_score_transparently():
    assert calculate_newsworthiness_score(assessment(impact=5)) > calculate_newsworthiness_score(assessment(impact=1))


def test_assessment_breakdown_contributions_sum_to_score_and_confidence_is_separate():
    from datetime import datetime, timezone
    from types import SimpleNamespace
    from app.research import build_assessment_history

    item = SimpleNamespace(
        id=1, conflict_id=9, impact=5, scale=3, severity=2, duration=4,
        proximity=1, public_interest=5, evidence_quality=2, score=66.25,
        rationale="A transparent rationale.", assessed_at=datetime(2026, 12, 20, tzinfo=timezone.utc),
    )
    result = build_assessment_history([item])[0]
    assert round(sum(x["contribution"] for x in result["score_components"].values()), 1) == item.score
    assert result["score_components"]["impact"]["weight"] == 0.25
    assert result["change_from_previous"] is None
    assert result["evidence_quality"] == 2


def test_assessment_history_compares_each_snapshot_with_the_previous_one():
    from datetime import datetime, timezone
    from types import SimpleNamespace
    from app.research import build_assessment_history

    older = SimpleNamespace(
        id=1, conflict_id=9, impact=2, scale=3, severity=3, duration=3,
        proximity=3, public_interest=3, evidence_quality=2, score=43.75,
        rationale="Earlier assessment.", assessed_at=datetime(2026, 12, 19, tzinfo=timezone.utc),
    )
    newer = SimpleNamespace(
        id=2, conflict_id=9, impact=4, scale=3, severity=3, duration=3,
        proximity=3, public_interest=3, evidence_quality=4, score=56.25,
        rationale="Updated assessment.", assessed_at=datetime(2026, 12, 20, tzinfo=timezone.utc),
    )
    result = build_assessment_history([newer, older])
    assert [row["id"] for row in result] == [2, 1]
    assert result[0]["change_from_previous"]["score_delta"] == 12.5
    assert result[0]["change_from_previous"]["confidence_delta"] == 2
    assert result[0]["change_from_previous"]["component_deltas"]["impact"] == 2
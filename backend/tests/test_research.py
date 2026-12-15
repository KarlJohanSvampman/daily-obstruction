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

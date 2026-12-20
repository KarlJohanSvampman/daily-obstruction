from app.media_attention import _percentile_ranks, build_attention_discrepancy


def test_percentile_ranks_keep_ties_equal_and_single_item_neutral():
    assert _percentile_ranks({1: 10, 2: 10, 3: 30}) == {1: 25.0, 2: 25.0, 3: 100.0}
    assert _percentile_ranks({9: 7}) == {9: 50.0}


def test_discrepancy_identifies_undercoverage_without_claiming_bias():
    records = [
        {"conflict_id": 1, "title": "High significance, little coverage", "newsworthiness_score": 90, "snapshot_days": 14, "unique_reporting_articles": 2},
        {"conflict_id": 2, "title": "Lower significance, much coverage", "newsworthiness_score": 20, "snapshot_days": 14, "unique_reporting_articles": 40},
        {"conflict_id": 3, "title": "No assessment", "newsworthiness_score": None, "snapshot_days": 14, "unique_reporting_articles": 12},
    ]
    result = build_attention_discrepancy(records)
    by_id = {item["conflict_id"]: item for item in result["items"]}
    assert by_id[1]["triage_signal"] == "potentially_undercovered"
    assert by_id[1]["discrepancy"] == 100.0
    assert by_id[2]["triage_signal"] == "potentially_overcovered"
    assert by_id[3]["triage_signal"] == "insufficient_data"
    assert "not evidence of media bias" in result["caveat"]


def test_insufficient_snapshot_history_is_not_treated_as_zero_attention():
    result = build_attention_discrepancy([
        {"conflict_id": 1, "title": "New conflict", "newsworthiness_score": 80, "snapshot_days": 2, "unique_reporting_articles": 0},
        {"conflict_id": 2, "title": "Established conflict", "newsworthiness_score": 20, "snapshot_days": 14, "unique_reporting_articles": 20},
    ])
    assert result["comparable_conflict_count"] == 1
    by_id = {item["conflict_id"]: item for item in result["items"]}
    assert by_id[1]["triage_signal"] == "insufficient_data"
    assert by_id[2]["triage_signal"] == "roughly_proportional"

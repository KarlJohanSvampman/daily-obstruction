from datetime import datetime, timezone

from app.conflict_developments import validate_development_output


def test_development_output_only_keeps_known_article_ids_and_safe_values():
    result = validate_development_output({
        "developments": [{
            "title": "Parliament approves emergency measure",
            "summary": "The legislature voted to approve the emergency measure after debate.",
            "development_type": "decision",
            "occurred_at": "2026-12-20T10:00:00Z",
            "article_ids": [7, 999, "8", True, 7],
            "confidence": 0.91,
        }, {
            "title": "x", "summary": "too short", "article_ids": [7],
        }],
    }, {7, 8})
    assert len(result) == 1
    assert result[0]["article_ids"] == [7]
    assert result[0]["development_type"] == "decision"
    assert result[0]["confidence"] == 0.91
    assert result[0]["occurred_at"] == datetime(2026, 12, 20, 10, 0, tzinfo=timezone.utc)


def test_unknown_type_and_invalid_date_are_downgraded_safely():
    result = validate_development_output({
        "developments": [{
            "title": "Negotiators resume talks",
            "summary": "Representatives returned to negotiations after a pause.",
            "development_type": "prediction",
            "occurred_at": "not-a-date",
            "article_ids": [3],
            "confidence": 1.4,
        }],
    }, {3})
    assert result[0]["development_type"] == "other"
    assert result[0]["occurred_at"] is None
    assert result[0]["confidence"] == 1.0

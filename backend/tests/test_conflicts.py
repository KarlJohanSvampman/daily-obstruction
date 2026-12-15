from app.conflicts import build_candidate_groups


def article(article_id, title, summary="", source="Outlet"):
    return {"id": article_id, "title": title, "summary": summary, "source_name": source}


def test_groups_articles_about_same_underlying_dispute():
    groups = build_candidate_groups([
        article(1, "Sudan army and RSF agree ceasefire talks", "Sudan conflict peace negotiations"),
        article(2, "Ceasefire talks resume between RSF and Sudan army", "Peace negotiations continue"),
        article(3, "Local football club announces new manager", "Fans welcome the appointment"),
    ])
    assert len(groups) == 1
    assert groups[0]["article_count"] == 2
    assert "sudan" in groups[0]["matching_terms"] or "ceasefire" in groups[0]["matching_terms"]


def test_unrelated_articles_are_not_grouped():
    groups = build_candidate_groups([
        article(1, "Central bank raises interest rates", "Inflation remains high"),
        article(2, "Wildfire forces evacuation of coastal town", "Emergency crews battle flames"),
    ])
    assert groups == []


def test_single_article_is_not_a_candidate_group():
    assert build_candidate_groups([article(1, "Election results announced")]) == []


def test_groups_can_chain_related_articles():
    groups = build_candidate_groups([
        article(1, "Gaza Israel ceasefire negotiations", "Talks continue"),
        article(2, "Israel Gaza border crossing talks", "Negotiators meet"),
        article(3, "Border crossing agreement reached Israel Gaza", "Ceasefire framework"),
    ])
    assert len(groups) == 1
    assert groups[0]["article_count"] == 3

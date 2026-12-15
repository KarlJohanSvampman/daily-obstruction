from types import SimpleNamespace

from app.api import evaluate_article


def rule(action, value, **kwargs):
    return SimpleNamespace(
        id=1, name=f"{action} {value}", scope=kwargs.get("scope", "global"),
        source_id=kwargs.get("source_id"), action=action, value=value,
        match_type=kwargs.get("match_type", "keyword"),
        field=kwargs.get("field", "both"), enabled=True,
    )


def test_exclude_rule_takes_precedence_and_explains_reason():
    status, reasons = evaluate_article("Local election update", "The mayor endorsed a candidate", 1, [
        rule("include", "election"), rule("exclude", "mayor")
    ])
    assert status == "excluded"
    assert any("excluded" in reason.lower() for reason in reasons)


def test_include_match_marks_article_relevant():
    status, reasons = evaluate_article("Election results", "Turnout increased", 1, [rule("include", "election")])
    assert status == "included"
    assert reasons


def test_unmatched_include_rules_keep_article_for_review():
    status, reasons = evaluate_article("A city festival opens", "Thousands attend", 1, [rule("include", "election")])
    assert status == "review"
    assert any("no include rule matched" in reason.lower() for reason in reasons)


def test_phrase_matches_across_word_boundaries():
    status, _ = evaluate_article("The ceasefire agreement", "Talks continue", 1, [
        rule("include", "ceasefire agreement", match_type="phrase")
    ])
    assert status == "included"


def test_title_only_rule_does_not_match_summary():
    status, _ = evaluate_article("City council meets", "Election campaign begins", 1, [
        rule("include", "election", field="title")
    ])
    assert status == "review"


def test_source_specific_rule_only_applies_to_its_source():
    status, _ = evaluate_article("Local election", "", 2, [
        rule("include", "election", scope="source", source_id=1)
    ])
    assert status == "included"

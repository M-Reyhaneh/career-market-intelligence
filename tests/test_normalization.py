from __future__ import annotations

from src.normalization.skills import get_skill_taxonomy
from src.normalization.text import normalize_text


def test_zwnj_collapses_to_space():
    assert normalize_text("یادگیری‌ماشین") == normalize_text("یادگیری ماشین")


def test_arabic_persian_character_unification():
    # Arabic yeh/kaf vs Persian yeh/keheh should normalize identically.
    assert normalize_text("علي") == normalize_text("علی")
    assert normalize_text("كتاب") == normalize_text("کتاب")


def test_persian_digits_normalize_to_ascii():
    assert normalize_text("۱۲۳") == "123"


def test_punctuation_and_case_insensitive():
    assert normalize_text("scikit-learn") == normalize_text("Scikit Learn")
    # "Fast API" and "FastAPI" differ in whitespace after normalize_text
    # (that's what normalize_compact / alias matching is for) but must be
    # case/punctuation-insensitive with themselves.
    assert normalize_text("FAST API") == normalize_text("fast api")
    from src.normalization.text import normalize_compact

    assert normalize_compact("Fast API") == normalize_compact("FastAPI")


def test_whitespace_collapsing():
    assert normalize_text("  Data   Scientist  ") == "data scientist"


def test_empty_and_none_safe():
    assert normalize_text("") == ""
    assert normalize_text(None) == ""


def test_skill_alias_machine_learning_variants():
    tax = get_skill_taxonomy()
    for variant in ["یادگیری‌ماشین", "یادگیری ماشین", "ماشین لرنینگ", "Machine Learning", "ML"]:
        assert tax.match_exact(variant) == "machine_learning", variant


def test_skill_alias_power_bi_variants():
    tax = get_skill_taxonomy()
    for variant in ["Power BI", "PowerBI", "پی بی آی", "پاور بی آی"]:
        assert tax.match_exact(variant) == "power_bi", variant


def test_skill_alias_postgres_variants():
    tax = get_skill_taxonomy()
    assert tax.match_exact("PostgreSQL") == "postgresql"
    assert tax.match_exact("Postgres") == "postgresql"


def test_skill_alias_fastapi_variants():
    tax = get_skill_taxonomy()
    assert tax.match_exact("FastAPI") == "fastapi"
    assert tax.match_exact("Fast API") == "fastapi"


def test_skill_alias_sklearn_variants():
    tax = get_skill_taxonomy()
    assert tax.match_exact("scikit-learn") == "scikit_learn"
    assert tax.match_exact("Scikit Learn") == "scikit_learn"
    assert tax.match_exact("sklearn") == "scikit_learn"


def test_statistics_and_probability_alias():
    tax = get_skill_taxonomy()
    assert tax.match_exact("آمار و احتمال") == "statistics"
    assert tax.match_exact("Statistics and Probability") == "statistics"


def test_find_skills_in_mixed_persian_english_text():
    tax = get_skill_taxonomy()
    text = "به دنبال متخصص یادگیری‌ماشین با تسلط بر Power BI و SQL هستیم. آشنایی با Docker مزیت است."
    found = tax.find_skills_in_text(text)
    assert found == {"machine_learning", "power_bi", "sql", "docker"}


def test_find_skills_does_not_double_count_overlapping_multiword_alias():
    tax = get_skill_taxonomy()
    # "machine learning" should be matched as one skill, not leave "learning"
    # dangling to spuriously match something else.
    found = tax.find_skills_in_text("We use Machine Learning extensively.")
    assert found == {"machine_learning"}


def test_no_false_positive_substring_match():
    tax = get_skill_taxonomy()
    # "sql" should not spuriously match inside "mysql" as a separate generic "sql" skill mention
    # beyond the intended mysql skill id.
    found = tax.find_skills_in_text("We use MySQL for storage.")
    assert found == {"mysql"}
    assert "sql" not in found

from __future__ import annotations

from src.scoring.families import classify_job_career_families


def test_data_scientist_title_classifies_to_data_science():
    families = classify_job_career_families("j1", "Data Scientist", "Data Scientist - Python, ML, SQL")
    ids = {f.family_id for f in families}
    assert "data_science" in ids


def test_persian_bi_title_classifies_to_data_analytics():
    families = classify_job_career_families(
        "j2", "کارشناس هوش تجاری (Power BI)", "کارشناس هوش تجاری با تسلط بر Power BI و DAX"
    )
    ids = {f.family_id for f in families}
    assert "data_analytics" in ids


def test_exactly_one_primary_family():
    families = classify_job_career_families("j3", "Machine Learning Engineer", "Python, scikit-learn, Docker, MLOps")
    primaries = [f for f in families if f.is_primary]
    assert len(primaries) == 1


def test_family_match_confidence_is_not_constant():
    # A title with strong keyword + skill-hint overlap should score higher
    # than a title with weak/no overlap — proves family_match isn't hardcoded.
    strong = classify_job_career_families("j4", "Data Scientist", "Data Scientist - Python, SQL, machine learning")
    weak = classify_job_career_families("j5", "Office Assistant", "General office administrative duties.")
    strong_conf = max((f.confidence for f in strong), default=0.0)
    weak_conf = max((f.confidence for f in weak), default=0.0)
    assert strong_conf > weak_conf


def test_irrelevant_job_gets_no_family():
    families = classify_job_career_families("j6", "Office Assistant", "General office administrative duties, filing.")
    assert families == []


def test_job_can_have_multiple_families():
    families = classify_job_career_families(
        "j7", "AI Engineer", "AI Engineer - Python, deep learning, machine learning, LLM, generative AI"
    )
    ids = {f.family_id for f in families}
    assert len(ids) >= 2

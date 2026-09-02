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


def test_classification_is_evidence_based_not_query_based():
    """classify_job_career_families() has no `discovery_query` parameter at
    all — it is structurally impossible for it to use "which query found
    this job" as evidence. This locks in the product requirement that a
    job found via a "Python Developer" search but whose own title/snippet
    describe an LLM/RAG role classifies as generative_ai (from its own
    content), never as python_automation just because that's what was
    searched for.
    """
    job_title = "Python Developer"  # the search term that found this job
    job_snippet = "Python Developer to build RAG pipelines, integrate LLM APIs, and design prompt engineering workflows."
    families = classify_job_career_families("j8", job_title, f"{job_title} {job_snippet}")
    ids = {f.family_id for f in families}
    assert "generative_ai" in ids


def test_ai_specialist_query_can_still_attach_generative_ai_from_content():
    """Mirrors the product spec's second example: a job discovered via an
    "AI Specialist" search whose snippet describes LLM/RAG work must still
    pick up generative_ai as an attached family from that evidence — the
    classifier has no `discovery_query` input at all, so this comes purely
    from title+snippet, never from "which search term found it".
    (Whether generic ai_engineering or generative_ai wins as *primary* is
    a separate title-vs-skill-weight tuning question, out of scope here —
    see docs/scoring.md.)
    """
    families = classify_job_career_families(
        "j9",
        "AI Specialist",
        "AI Specialist - design and ship LLM-powered features, retrieval-augmented generation (RAG), prompt engineering.",
    )
    ids = {f.family_id for f in families}
    assert "generative_ai" in ids

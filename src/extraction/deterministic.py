"""Deterministic structured-requirement extraction.

Parses enriched job description text (see data/fixtures/enriched_descriptions.json
for the expected Required/Preferred/Experience/Education section pattern)
into structured `JobSkillRequirement` rows without calling an LLM. This is
the "do deterministic processing before LLM processing" step from the spec
— LLM extraction (src/extraction/llm_extraction.py) is only ever a
second-pass refinement, never a replacement for this.

Never invents a `required_level` the text doesn't state.
"""
from __future__ import annotations

import re

from src.models.enums import RequirementType, WorkMode
from src.models.skill import JobSkillRequirement
from src.normalization.skills import get_skill_taxonomy
from src.normalization.text import normalize_text

def _header(phrase: str) -> str:
    """A header phrase followed by either ':' (consumed, inline "Label:
    content" style, e.g. "Required: Python, SQL") or immediate end-of-line
    (bare-header style, e.g. "Required Qualifications\\nPython, SQL...") —
    `$` matches before every '\\n' under re.MULTILINE, not just string end.

    Deliberately NOT anchored to line-start: the (colon-or-line-end)
    requirement alone is precise enough (a mid-sentence "...as required by
    the client" is never immediately followed by ':' or a newline), so no
    `^` is needed and the same pattern matches both inline and bare-header
    real-world postings (see docs/data-quality.md).
    """
    return phrase + r"\s*(?::|$)"


_SECTION_MARKERS: list[tuple[str, str]] = [
    # English headers. Real postings (see docs/data-quality.md) use many
    # header shapes beyond a bare "Required:" — "Required Qualifications",
    # "Required Skills", "key Requirements", bare "Requirements", "What
    # You'll Bring".
    (_header(r"required"), "required"),
    (_header(r"required\s+qualifications?"), "required"),
    (_header(r"required\s+skills?"), "required"),
    (_header(r"requirements?"), "required"),
    (_header(r"key\s+requirements"), "required"),
    (_header(r"what\s+you'?ll\s+bring"), "required"),
    (_header(r"must[\s-]haves?"), "required"),
    (_header(r"preferred"), "preferred"),
    (_header(r"preferred\s+qualifications?"), "preferred"),
    (_header(r"preferred\s*/\s*optional\s+skills?"), "preferred"),
    (_header(r"nice[\s-]to[\s-]haves?"), "preferred"),
    (_header(r"bonus\s+points?"), "preferred"),
    # Persian headers — several real header phrasings beyond the original
    # "نیازمندی‌های الزامی:", per the Persian required/preferred vocabulary
    # this milestone asks for (see docs/data-quality.md).
    (r"نیازمندی[‌ ]*های الزامی\s*:", "required"),
    (_header(r"مهارت[‌ ]*های الزامی"), "required"),
    (_header(r"مهارت[‌ ]*های مورد نیاز"), "required"),
    (_header(r"توانمندی[‌ ]*های تخصصی"), "required"),
    (_header(r"مزیت محسوب می[‌ ]*شود"), "preferred"),
    (_header(r"امتیاز محسوب می[‌ ]*شود"), "preferred"),
    (_header(r"مهارت[‌ ]*های امتیازی"), "preferred"),
    (r"ترجیحاً?\s*:", "preferred"),
    (r"experience\s*:", "experience"),
    (r"سابقه کار\s*:", "experience"),
    (_header(r"حداقل سابقه کار"), "experience"),
    (r"education\s*:", "education"),
    (r"تحصیلات\s*:", "education"),
    (_header(r"حداقل مدرک تحصیلی"), "education"),
    (_header(r"responsibilities"), "responsibilities"),
    (r"وظایف\s*:", "responsibilities"),
    (r"مسئولیت[‌ ]*ها\s*:", "responsibilities"),
]

# Phrase-level requirement-strength cues (Persian + English). Checked per
# LINE/bullet, not per section: a bullet's own wording always wins over its
# enclosing section header when the two disagree (e.g. a "مهارت‌های مورد
# نیاز" / "required skills" section that still phrases one bullet as
# "آشنایی با..." reads as genuinely softer than "تسلط به..." in the same
# section, and should be scored as preferred, not required).
_REQUIRED_CUES = [
    "الزامی", "ضروری", "تسلط کامل", "آشنایی کامل", "مسلط به", "تسلط به", "مسلط بودن",
    "must have", "mandatory", "must-have",
]
_PREFERRED_CUES = [
    "مزیت محسوب می‌شود", "مزیت محسوب می شود", "امتیاز محسوب می‌شود", "امتیاز محسوب می شود",
    "دارای امتیاز", "ترجیحاً", "ترجیحا", "آشنایی با",
    "nice to have", "plus", "advantage", "bonus", "preferred but not required",
]

_EXPERIENCE_NUMBER_RE = re.compile(r"(\d+(?:\.\d+)?)\s*\+?\s*(?:years|سال)", re.IGNORECASE)
_MAX_PLAUSIBLE_EXPERIENCE_YEARS = 20.0

_PERSIAN_NUMBER_WORDS = {
    "صفر": 0, "یک": 1, "دو": 2, "سه": 3, "چهار": 4, "پنج": 5,
    "شش": 6, "هفت": 7, "هشت": 8, "نه": 9, "ده": 10,
}
_PERSIAN_EXPERIENCE_WORD_RE = re.compile(
    r"(" + "|".join(_PERSIAN_NUMBER_WORDS) + r")\s*(?:تا\s*(?:"
    + "|".join(_PERSIAN_NUMBER_WORDS) + r"|\d+))?\s*\+?\s*سال"
)

_SENIORITY_KEYWORDS = {
    "senior": "senior",
    "lead": "lead",
    "principal": "principal",
    "ارشد": "senior",
    "junior": "junior",
    "entry": "junior",
    "کارآموز": "intern",
    "intern": "intern",
}

_REMOTE_KEYWORDS = ["remote", "دورکاری", "دور کاری"]
_HYBRID_KEYWORDS = ["hybrid", "ترکیبی", "هیبرید"]

# Boundary-only markers: real full-page extractions (see docs/data-quality.md
# — Tavily URL extraction) place a "key Requirements" or "Requirements"
# header near the top of the page, then unrelated marketing/"About the
# role" prose, THEN the real prose requirements further down, all with no
# recognized marker in between. Without a boundary, the requirements
# segment silently swallows that marketing prose too (any skill-taxonomy
# word mentioned in the company blurb would misread as a requirement).
# These markers close the current segment but are never a category
# themselves — see `category=None` handling in `_find_marker_spans`.
_NEUTRAL_BOUNDARY_MARKERS: list[str] = [
    _header(r"job\s+description"),
    _header(r"full\s+job\s+description"),
    _header(r"about\s+(?:the\s+)?(?:role|company|us)"),
    _header(r"what\s+you'?ll\s+do"),
    _header(r"why\s+join"),
    r"توضیحات بیشتر\s*",
    r"درباره شرکت\s*",
    r"معرفی شرکت\s*",
    _header(r"شرح موقعیت شغلی"),
    _header(r"شرح شغل و وظایف"),
]


def _find_marker_spans(text: str) -> list[tuple[int, int, str | None]]:
    spans: list[tuple[int, int, str | None]] = []
    for pattern, category in _SECTION_MARKERS:
        for m in re.finditer(pattern, text, flags=re.IGNORECASE | re.MULTILINE):
            spans.append((m.start(), m.end(), category))
    for pattern in _NEUTRAL_BOUNDARY_MARKERS:
        for m in re.finditer(pattern, text, flags=re.IGNORECASE | re.MULTILINE):
            spans.append((m.start(), m.end(), None))
    spans.sort(key=lambda s: s[0])
    return spans


def _segments_by_category(text: str) -> dict[str, list[str]]:
    spans = _find_marker_spans(text)
    segments: dict[str, list[str]] = {}
    for i, (_, end, category) in enumerate(spans):
        if category is None:
            continue
        next_start = spans[i + 1][0] if i + 1 < len(spans) else len(text)
        segment = text[end:next_start].strip(" \n\t.،,")
        segments.setdefault(category, []).append(segment)
    return segments


def _split_lines(text: str) -> list[str]:
    """Splits on bullet/newline boundaries AND on sentence-ending periods
    ('. ' — a period followed by whitespace, so "e.g." / "Node.js" don't
    split). This matters for the free-floating cue pass in particular:
    a posting with no bullet list at all, just flowing prose ("X is
    required. Y is preferred."), still needs each clause isolated so one
    sentence's required cue can't bleed into the next sentence's skill.
    """
    lines = re.split(r"[\n•\r]+|\.\s+", text)
    return [line.strip(" -\t.،,*") for line in lines if line.strip(" -\t.،,*")]


def _line_cue_type(line: str) -> RequirementType | None:
    line_norm = normalize_text(line)
    if any(normalize_text(c) in line_norm for c in _REQUIRED_CUES):
        return RequirementType.REQUIRED
    if any(normalize_text(c) in line_norm for c in _PREFERRED_CUES):
        return RequirementType.PREFERRED
    return None


def extract_requirements_from_text(text: str) -> list[JobSkillRequirement]:
    """Extract structured requirement rows from Required/Preferred evidence.

    Two passes, both evidence-based and never inventing a `required_level`:

    1. Section-scoped: within a recognized Required/Preferred section (see
       `_SECTION_MARKERS`), each line is classified by that section's
       default type UNLESS the line itself carries an explicit strength
       cue (`_line_cue_type`) that says otherwise — e.g. a "Required
       Skills" section that phrases one bullet as "آشنایی با..." (mere
       familiarity) reads as genuinely softer than "تسلط به..." in the
       same section, so the line's own wording wins.
    2. Free-floating: lines anywhere in the text (even outside any
       recognized section) that carry an explicit cue phrase are also
       captured, at slightly lower confidence — this is what lets a
       posting with no clean Required/Preferred headers at all still
       yield evidence-based requirement rows.
    """
    if not text:
        return []
    taxonomy = get_skill_taxonomy()
    requirements: list[JobSkillRequirement] = []
    seen: set[tuple[str, str]] = set()

    def _add(skill_id: str, req_type: RequirementType, evidence: str, confidence: float) -> None:
        key = (skill_id, req_type.value)
        if key in seen:
            return
        seen.add(key)
        requirements.append(
            JobSkillRequirement(
                skill_id=skill_id,
                requirement_type=req_type,
                required_level=None,
                is_hard_requirement=req_type == RequirementType.REQUIRED,
                evidence_text=evidence.strip()[:220],
                confidence=confidence,
            )
        )

    segments = _segments_by_category(text)
    for category, default_type in (("required", RequirementType.REQUIRED), ("preferred", RequirementType.PREFERRED)):
        for segment in segments.get(category, []):
            for line in _split_lines(segment):
                cue_type = _line_cue_type(line)
                effective_type = cue_type or default_type
                confidence = 0.85 if cue_type else 0.75
                for skill_id in taxonomy.find_skills_in_text(line):
                    _add(skill_id, effective_type, line, confidence)

    for line in _split_lines(text):
        cue_type = _line_cue_type(line)
        if cue_type is None:
            continue
        for skill_id in taxonomy.find_skills_in_text(line):
            _add(skill_id, cue_type, line, 0.65)

    return requirements


def extract_experience_years(text: str) -> float | None:
    if not text:
        return None
    segments = _segments_by_category(text).get("experience", [])
    search_space = " ".join(segments) if segments else text
    match = _EXPERIENCE_NUMBER_RE.search(search_space)
    if match:
        years = float(match.group(1))
        # Sanity ceiling: real full-page extractions have been observed to
        # collapse a dash-separated range ("2-4 years") into "24 years"
        # when the source page's en-dash doesn't survive text extraction
        # (see docs/data-quality.md). No Iran market posting in this
        # product's sample realistically requires 20+ years, so a value
        # at/above that reads as a text-extraction artifact, not a
        # genuine requirement — refusing it is safer than reporting a
        # number the ad never actually stated.
        return years if years < _MAX_PLAUSIBLE_EXPERIENCE_YEARS else None

    # Persian word-number fallback (e.g. "سه تا شش سال" = "three to six
    # years" -> take the lower bound, 3, as the stated minimum). Only
    # applied within a recognized "experience" section — never scanned
    # over free text — to avoid mistaking an unrelated number word
    # elsewhere in the posting for a stated experience requirement.
    if not segments:
        return None
    search_norm = normalize_text(search_space)
    if "کمتر" in search_norm:
        # "کمتر از سه سال" ("less than three years") states an upper
        # bound, not a minimum — never invent a required floor from it.
        return None
    if "بدون سابقه" in search_norm or "بدون نیاز به سابقه" in search_norm:
        return 0.0
    word_match = _PERSIAN_EXPERIENCE_WORD_RE.search(search_space)
    if word_match:
        return float(_PERSIAN_NUMBER_WORDS[word_match.group(1)])
    return None


def extract_education_requirement(text: str) -> str:
    """Only the first line of the matched segment: a structured page field
    (e.g. Jobinja's "حداقل مدرک تحصیلی" value) is exactly one line, and
    without a following marker to bound it, the raw segment can otherwise
    run on into unrelated footer boilerplate ("این آگهی منقضی شده است...").
    """
    segments = _segments_by_category(text).get("education", [])
    if not segments:
        return ""
    lines = _split_lines(segments[0])
    return lines[0] if lines else ""


def extract_responsibilities_summary(text: str) -> str:
    segments = _segments_by_category(text).get("responsibilities", [])
    return segments[0] if segments else ""


def infer_seniority(title: str, text: str = "") -> str:
    combined_norm = normalize_text(f"{title} {text}")
    for keyword, label in _SENIORITY_KEYWORDS.items():
        if normalize_text(keyword) in combined_norm:
            return label
    return "unspecified"


def infer_work_mode(location: str, text: str = "") -> WorkMode:
    combined_norm = normalize_text(f"{location} {text}")
    if any(normalize_text(k) in combined_norm for k in _REMOTE_KEYWORDS):
        return WorkMode.REMOTE
    if any(normalize_text(k) in combined_norm for k in _HYBRID_KEYWORDS):
        return WorkMode.HYBRID
    if location.strip():
        return WorkMode.ONSITE
    return WorkMode.UNKNOWN

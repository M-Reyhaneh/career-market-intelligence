"""Shared enums used across the data model.

Kept in one place so scoring/analysis code can compare against a single
source of truth instead of magic strings scattered through the codebase.
"""
from __future__ import annotations

from enum import Enum


class DataCompleteness(str, Enum):
    """How much real information we actually have about a discovered job.

    A search snippet is NOT equivalent to full job requirements — this
    field exists precisely to prevent that conflation downstream.
    """

    DISCOVERY_ONLY = "discovery_only"
    PARTIALLY_ENRICHED = "partially_enriched"
    SUBSTANTIALLY_ENRICHED = "substantially_enriched"
    FULL_REQUIREMENTS_AVAILABLE = "full_requirements_available"


_COMPLETENESS_ORDER = {
    DataCompleteness.DISCOVERY_ONLY: 0,
    DataCompleteness.PARTIALLY_ENRICHED: 1,
    DataCompleteness.SUBSTANTIALLY_ENRICHED: 2,
    DataCompleteness.FULL_REQUIREMENTS_AVAILABLE: 3,
}


def completeness_at_least(value: DataCompleteness, minimum: DataCompleteness) -> bool:
    return _COMPLETENESS_ORDER[value] >= _COMPLETENESS_ORDER[minimum]


class FitConfidence(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class ActivityStatus(str, Enum):
    CONFIRMED_ACTIVE = "confirmed_active"
    PROBABLY_ACTIVE = "probably_active"
    UNKNOWN = "unknown"
    CLOSED = "closed"


class Proficiency(str, Enum):
    NONE = "none"
    BASIC = "basic"
    WORKING = "working"
    PROFICIENT = "proficient"
    ADVANCED = "advanced"


class EvidenceSource(str, Enum):
    EDUCATION = "education"
    PROJECT = "project"
    RESEARCH = "research"
    WORK = "work"
    COURSEWORK = "coursework"
    SELF_ASSESSMENT = "self_assessment"


class EvidenceStrength(str, Enum):
    WEAK = "weak"
    MODERATE = "moderate"
    STRONG = "strong"


class RequirementType(str, Enum):
    REQUIRED = "required"
    PREFERRED = "preferred"
    CONTEXTUAL = "contextual"


class DiscoveryMethod(str, Enum):
    WEB_SEARCH = "web_search"
    FIXTURE = "fixture"
    MOCK = "mock"
    MANUAL = "manual"


class ApplyRecommendation(str, Enum):
    APPLY_NOW = "apply_now"
    APPLY_AND_BUILD_CONCURRENTLY = "apply_and_build_concurrently"
    BUILD_QUICK_PROOF_FIRST = "build_quick_proof_first"
    LONGER_TERM = "longer_term"


class ProjectEffort(str, Enum):
    QUICK_PROOF = "quick_proof"          # ~4-8 hours
    MICRO_PROJECT = "micro_project"      # ~1-3 days
    FLAGSHIP_PROJECT = "flagship_project"  # ~1-2 weeks


class WorkMode(str, Enum):
    ONSITE = "onsite"
    REMOTE = "remote"
    HYBRID = "hybrid"
    UNKNOWN = "unknown"


class SkillCategory(str, Enum):
    PROGRAMMING = "programming"
    SQL_DATABASE = "sql_database"
    BI_ANALYTICS = "bi_analytics"
    MACHINE_LEARNING = "machine_learning"
    DEEP_LEARNING = "deep_learning"
    GENERATIVE_AI = "generative_ai"
    BACKEND_API = "backend_api"
    CLOUD = "cloud"
    DEVOPS = "devops"
    DATA_ENGINEERING = "data_engineering"
    STATISTICS_MATH = "statistics_math"
    RESEARCH = "research"
    DOMAIN_BIOINFORMATICS = "domain_bioinformatics"
    MARKETING_ANALYTICS = "marketing_analytics"
    SOFT_PROFESSIONAL = "soft_professional"

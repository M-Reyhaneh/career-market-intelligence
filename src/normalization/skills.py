"""Skill taxonomy loading + alias-based skill matching.

Deliberately separate from any scorer: scorers call into this module for
"which skill ids are mentioned in this text", they never re-implement
alias logic themselves (see docs/decisions.md — normalization must not be
buried inside scorers).
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from src.config.settings import load_skills_config
from src.models.enums import SkillCategory
from src.models.skill import Skill
from src.normalization.text import normalize_text


@dataclass(frozen=True)
class _AliasEntry:
    skill_id: str
    words: tuple[str, ...]


class SkillTaxonomy:
    """Holds the full skill list plus a normalized alias index."""

    def __init__(self, skills: list[Skill]):
        self.skills: dict[str, Skill] = {s.id: s for s in skills}
        self._alias_entries: list[_AliasEntry] = self._build_alias_entries(skills)

    @staticmethod
    def _build_alias_entries(skills: list[Skill]) -> list[_AliasEntry]:
        entries: list[_AliasEntry] = []
        seen: set[tuple[str, ...]] = set()
        for skill in skills:
            candidate_terms = [skill.name, skill.id, *skill.aliases]
            for term in candidate_terms:
                normalized = normalize_text(term)
                if not normalized:
                    continue
                words = tuple(normalized.split(" "))
                key = (skill.id, *words)
                if key in seen:
                    continue
                seen.add(key)
                entries.append(_AliasEntry(skill_id=skill.id, words=words))
        # Longest alias first so multi-word aliases win over single-word ones.
        entries.sort(key=lambda e: len(e.words), reverse=True)
        return entries

    def get(self, skill_id: str) -> Skill | None:
        return self.skills.get(skill_id)

    def skills_by_category(self, category: SkillCategory) -> list[Skill]:
        return [s for s in self.skills.values() if s.category == category]

    def match_exact(self, text: str) -> str | None:
        """Whole-string match: normalized `text` equals some alias exactly."""
        normalized = normalize_text(text)
        if not normalized:
            return None
        words = tuple(normalized.split(" "))
        for entry in self._alias_entries:
            if entry.words == words:
                return entry.skill_id
        return None

    def find_skills_in_text(self, text: str) -> set[str]:
        """Greedy longest-alias-first scan over normalized `text`'s words.

        Returns the set of skill ids whose aliases appear as whole-word
        (word-boundary) sequences. A word span is only ever consumed by
        one match, so "machine learning" (one skill) does not also let a
        shorter overlapping alias claim the same words.
        """
        normalized = normalize_text(text)
        if not normalized:
            return set()
        words = normalized.split(" ")
        n = len(words)
        used = [False] * n
        found: set[str] = set()

        for entry in self._alias_entries:
            length = len(entry.words)
            if length == 0 or length > n:
                continue
            for i in range(n - length + 1):
                if any(used[i : i + length]):
                    continue
                if tuple(words[i : i + length]) == entry.words:
                    found.add(entry.skill_id)
                    for k in range(i, i + length):
                        used[k] = True
        return found


@lru_cache(maxsize=1)
def get_skill_taxonomy() -> SkillTaxonomy:
    raw = load_skills_config()
    skills = [
        Skill(id=item["id"], name=item["name"], category=SkillCategory(item["category"]), aliases=item.get("aliases", []))
        for item in raw
    ]
    return SkillTaxonomy(skills)

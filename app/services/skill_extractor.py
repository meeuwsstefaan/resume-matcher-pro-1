from __future__ import annotations

import re

from app.services.support.skill_keywords import DEFAULT_SKILL_KEYWORDS

# Business logic layer

_WORD_CHAR = r"[A-Za-z0-9_]"


def _compile_skill_patterns(vocab: set[str]) -> dict[str, re.Pattern[str]]:
    compiled: dict[str, re.Pattern[str]] = {}
    for term in vocab:
        escaped = re.escape(term)
        pattern = rf"(?<!{_WORD_CHAR}){escaped}(?!{_WORD_CHAR})"
        compiled[term] = re.compile(pattern)
    return compiled


_DEFAULT_VOCAB: frozenset[str] = frozenset(v.lower() for v in DEFAULT_SKILL_KEYWORDS)
_DEFAULT_PATTERNS: dict[str, re.Pattern[str]] = _compile_skill_patterns(set(_DEFAULT_VOCAB))


def extract_skills(freelancer_full_name: str, text: str, vocabulary: set[str] | None = None) -> list[str]:
    t = (text or "").lower()

    if vocabulary is None:
        patterns = _DEFAULT_PATTERNS
    else:
        vocab = {v.lower() for v in vocabulary}
        patterns = _compile_skill_patterns(vocab)

    found = set()
    for term, rx in patterns.items():
        if rx.search(t):
            found.add(term)

    return sorted(found)
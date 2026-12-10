"""Pure text helpers: whitespace normalization, char-bigram overlap,
verbatim numeric-literal extraction. Zero I/O, standard library only."""

from __future__ import annotations

import re
from typing import Set

# Rule ① normalization: remove every whitespace char, then compare.
_WS_RE = re.compile(r"\s+")

# Rule ④ verbatim tokens, longest-match-first alternation:
#   full date | short date | percentage | currency amount | unit-suffixed number | bare number
# Deliberate policy: NO number normalization. `15日` vs `15 日`,
# `2026-03-01` vs `2026/3/1` extract to different token strings and count
# as different — normalization belongs to the extraction stage, not here.
NUMERIC_TOKEN_RE = re.compile(
    r"\d{4}[-/年]\d{1,2}[-/月]\d{1,2}日?"        # 2026-03-01 / 2026/3/1 / 2026年3月1日
    r"|\d{1,2}月\d{1,2}日"                       # 3月1日
    r"|\d+(?:\.\d+)?%"                           # 85% / 12.5%
    r"|[¥￥$€]\s?\d[\d,]*(?:\.\d+)?"             # ¥1,200.50 / $300
    r"|\d[\d,]*(?:\.\d+)?\s?(?:万元|美元|元|万|日|号|个|人|家|场|次|间|位|名|层|栋|天|单)"
    r"|\d[\d,]*(?:\.\d+)?"                       # bare number (comma groups kept verbatim)
)


def normalize_whitespace(text: str) -> str:
    """Remove all whitespace (rule ① comparison basis)."""
    return _WS_RE.sub("", text)


def char_bigrams(text: str) -> Set[str]:
    """Set of character bigrams of whitespace-normalized text."""
    t = normalize_whitespace(text)
    return {t[i : i + 2] for i in range(len(t) - 1)} if len(t) >= 2 else set()


def overlap_ratio(item_text: str, segment_texts: list[str]) -> float:
    """Containment overlap: |bigrams(item) ∩ bigrams(cited segments)| /
    |bigrams(item)|. 0.0 when the item has no bigrams."""
    item_bi = char_bigrams(item_text)
    if not item_bi:
        return 0.0
    seg_bi: Set[str] = set()
    for t in segment_texts:
        seg_bi |= char_bigrams(t)
    return len(item_bi & seg_bi) / len(item_bi)


def numeric_tokens(text: str) -> list[str]:
    """All verbatim numeric literals (dates/numbers/percentages/amounts)."""
    return [m.group(0) for m in NUMERIC_TOKEN_RE.finditer(text)]

"""Unit tests for CitationVerifier — the five rules, the 0.14/0.15/0.16
boundary triple, the drop counter, and the calibration report numbers.

AC mapping (ticket verbatim):
  AC1 segment_ids 指向不存在分段时产生 CITATION_MISSING（单元测试）        -> test_ac1_citation_missing / test_ac1_empty_segment_ids
  AC2 条目中出现原文没有的数字时产生 UNSUPPORTED_NUMBER（单元测试）        -> test_ac2_unsupported_number (+ date/amount variants)
  AC3 不是原文子串的 evidence_quote 候选被丢弃且计数加 1（单元测试）       -> test_ac3_quote_candidate_dropped_and_counted
  AC4 标定报告给出 20 个编造反例的检出数与 20 个正例的误报数               -> test_ac4_calibration_report_numbers
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from citation_verifier import (  # noqa: E402
    CitationCandidate,
    DEFAULT_THRESHOLD,
    LintIssue,
    Segment,
    SummaryItem,
    VerifierResult,
    verify,
)
from citation_verifier.normalize import (  # noqa: E402
    char_bigrams,
    numeric_tokens,
    overlap_ratio,
)

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "calibration" / "fixtures.json"
REPORT = ROOT / "report" / "calibration_report.md"


def rules_of(result: VerifierResult) -> list[str]:
    return [i.rule for i in result.issues]


# ---------------------------------------------------------------- helpers

def seg(sid: str, text: str, speaker: str | None = None) -> Segment:
    return Segment(id=sid, text=text, speaker_code=speaker)


def item(
    iid: str,
    text: str,
    citations: list[tuple[str, str]],
    itype: str = "point",
    owner: str | None = None,
) -> SummaryItem:
    return SummaryItem(
        id=iid,
        item_type=itype,
        text=text,
        citations=[CitationCandidate(segment_id=s, evidence_quote=q) for s, q in citations],
        owner_code=owner,
    )


def boundary_texts(shared_bigrams: int) -> tuple[str, str]:
    """Build (item_text, segment_text) where the item has exactly 100
    distinct char bigrams and exactly `shared_bigrams` of them appear in
    the segment (padding chars are disjoint from the item alphabet)."""
    alphabet = "".join(chr(0x4E00 + i) for i in range(101))  # 101 chars -> 100 bigrams
    pad = "".join(chr(0x9FA5 + i) for i in range(30))
    item_text = alphabet  # 101 distinct chars, 100 distinct bigrams
    # segment keeps a prefix of the item: k+1 chars -> k shared bigrams
    segment_text = alphabet[: shared_bigrams + 1] + pad
    return item_text, segment_text


# ------------------------------------------------- AC1: CITATION_MISSING

def test_ac1_citation_missing() -> None:
    """AC1: segment_ids pointing to nonexistent segments -> error CITATION_MISSING."""
    items = [
        item("ITM-1", "会员满意度稳步提升。", [("SEG-NOPE", "会员满意度稳步提升")])
    ]
    segments = [seg("SEG-1", "会员满意度稳步提升。")]
    result = verify(items, segments)
    assert "CITATION_MISSING" in rules_of(result)
    issue = next(i for i in result.issues if i.rule == "CITATION_MISSING")
    assert issue.severity == "error"
    assert issue.segment_id == "SEG-NOPE"


def test_ac1_empty_segment_ids() -> None:
    """An item citing nothing errors as well."""
    items = [item("ITM-1", "无引用的要点。", [])]
    segments = [seg("SEG-1", "无引用的要点。")]
    result = verify(items, segments)
    assert "CITATION_MISSING" in rules_of(result)
    assert result.issues[0].severity == "error"


def test_ac1_all_candidates_dropped_leads_to_missing() -> None:
    """An item whose only candidate failed rule ① has no surviving citation
    and is reported by rule ②."""
    items = [
        item("ITM-1", "原文说下周开会。", [("SEG-1", "原文说下周开会呀")])
    ]
    segments = [seg("SEG-1", "原文说下周开会。")]
    result = verify(items, segments)
    assert result.dropped_candidates == 1
    assert "CITATION_MISSING" in rules_of(result)


# --------------------------------------------- AC2: UNSUPPORTED_NUMBER

def test_ac2_unsupported_number() -> None:
    """AC2: a number in the item absent from the cited segment -> error."""
    items = [
        item("ITM-1", "本月新增会员企业15家。", [("SEG-1", "本月新增会员企业12家。")])
    ]
    segments = [seg("SEG-1", "本月新增会员企业12家。")]
    result = verify(items, segments)
    assert "UNSUPPORTED_NUMBER" in rules_of(result)
    issue = next(i for i in result.issues if i.rule == "UNSUPPORTED_NUMBER")
    assert issue.severity == "error"


def test_ac2_date_written_differently_errors() -> None:
    """Deliberate policy: no number normalization — 2026-03-01 vs 2026/3/1
    count as different."""
    items = [item("ITM-1", "工程定于2026/3/1进场。", [("SEG-1", "工程定于2026-03-01进场。")])]
    segments = [seg("SEG-1", "工程定于2026-03-01进场。")]
    result = verify(items, segments)
    assert "UNSUPPORTED_NUMBER" in rules_of(result)


def test_ac2_whitespace_number_variant_errors() -> None:
    """`15日` vs `15 日` count as different (verbatim policy)."""
    items = [item("ITM-1", "活动定在15日举行。", [("SEG-1", "活动定在15 日举行。")])]
    segments = [seg("SEG-1", "活动定在15 日举行。")]
    result = verify(items, segments)
    assert "UNSUPPORTED_NUMBER" in rules_of(result)


def test_ac2_fabricated_amount_is_ai_computed() -> None:
    """An amount present only in the item means the AI computed an amount."""
    items = [
        item(
            "ITM-1",
            "装修工程收尾，总价30万元。",
            [("SEG-1", "装修工程已经收尾，验收合格后即可交付使用。")],
            itype="action_item",
            owner="SPK-A",
        )
    ]
    segments = [seg("SEG-1", "装修工程已经收尾，验收合格后即可交付使用。", "SPK-A")]
    result = verify(items, segments)
    assert "UNSUPPORTED_NUMBER" in rules_of(result)


def test_ac2_matching_number_passes() -> None:
    items = [item("ITM-1", "本月新增会员企业12家。", [("SEG-1", "本月新增会员企业12家。")])]
    segments = [seg("SEG-1", "本月新增会员企业12家。")]
    result = verify(items, segments)
    assert "UNSUPPORTED_NUMBER" not in rules_of(result)


def test_numeric_tokens_extraction() -> None:
    tokens = numeric_tokens("2026-03-01进场，预算¥1,200.50，完成85%，共3天， see 2026/3/1")
    assert "2026-03-01" in tokens
    assert "¥1,200.50" in tokens
    assert "85%" in tokens
    assert "3天" in tokens
    assert "2026/3/1" in tokens


# ------------------------------------- AC3: quote drop rule with counter

def test_ac3_quote_candidate_dropped_and_counted() -> None:
    """AC3: a candidate whose evidence_quote is not a substring of the
    segment original is dropped and the drop counter increments by 1."""
    segments = [seg("SEG-1", "本周共接待9批次参观。")]
    items = [
        item("ITM-1", "本周共接待9批次参观。", [("SEG-1", "本周共接待9批次参观。")]),
        item("ITM-2", "参观接待情况良好。", [("SEG-1", "本周接待了10批次参观")]),  # altered char
    ]
    result = verify(items, segments)
    assert result.dropped_candidates == 1
    assert "CITATION_MISSING" in rules_of(result)  # ITM-2 left without citation


def test_quote_differing_only_in_whitespace_passes() -> None:
    """Rule ① compares after whitespace normalization."""
    segments = [seg("SEG-1", "本月出租率达到了85%。")]
    items = [
        item("ITM-1", "出租率85%。", [("SEG-1", "本月出租率达到了\n85%。")])
    ]
    result = verify(items, segments)
    assert result.dropped_candidates == 0
    assert "CITATION_MISSING" not in rules_of(result)


def test_quote_one_altered_character_fails_and_counter_increments() -> None:
    segments = [seg("SEG-1", "完成消防通道标识更新。")]
    items = [item("ITM-1", "消防通道标识更新。", [("SEG-1", "完成消防通遒标识更新")])]  # 道->遒
    result = verify(items, segments)
    assert result.dropped_candidates == 1


def test_ac3_two_invalid_candidates_counter_is_two() -> None:
    segments = [seg("SEG-1", "数据A。"), seg("SEG-2", "数据B。")]
    items = [
        item(
            "ITM-1",
            "要点。",
            [("SEG-1", "不存在的引用X"), ("SEG-2", "不存在的引用Y")],
        )
    ]
    result = verify(items, segments)
    assert result.dropped_candidates == 2


# ----------------------------------------- rule ③ boundary triple 0.14/0.15/0.16

def _weak_pair(shared: int):
    item_text, segment_text = boundary_texts(shared)
    return (
        [item("ITM-B", item_text, [("SEG-B", segment_text)])],
        [seg("SEG-B", segment_text)],
    )


def test_citation_weak_boundary_0_14_warns() -> None:
    items, segments = _weak_pair(14)  # overlap = 14/100 = 0.14
    result = verify(items, segments, threshold=DEFAULT_THRESHOLD)
    assert "CITATION_WEAK" in rules_of(result)
    issue = next(i for i in result.issues if i.rule == "CITATION_WEAK")
    assert issue.severity == "warn"


def test_citation_weak_boundary_0_15_passes() -> None:
    """overlap == threshold passes (>=)."""
    items, segments = _weak_pair(15)  # 15/100 == 0.15
    result = verify(items, segments, threshold=DEFAULT_THRESHOLD)
    assert "CITATION_WEAK" not in rules_of(result)


def test_citation_weak_boundary_0_16_passes() -> None:
    items, segments = _weak_pair(16)  # 16/100 == 0.16
    result = verify(items, segments, threshold=DEFAULT_THRESHOLD)
    assert "CITATION_WEAK" not in rules_of(result)


def test_threshold_is_configurable() -> None:
    items, segments = _weak_pair(14)  # overlap 0.14
    assert "CITATION_WEAK" not in rules_of(verify(items, segments, threshold=0.10))
    assert "CITATION_WEAK" in rules_of(verify(items, segments, threshold=0.20))


def test_default_threshold_constant() -> None:
    assert DEFAULT_THRESHOLD == 0.15


def test_overlap_ratio_exact_values() -> None:
    item_text, segment_text = boundary_texts(15)
    assert overlap_ratio(item_text, [segment_text]) == 0.15
    assert len(char_bigrams(item_text)) == 100


# --------------------------------------------- rule ⑤ OWNER_NOT_IN_SEGMENT

def test_owner_not_in_segment_warns() -> None:
    segments = [seg("SEG-1", "由运营组跟进续约事宜。", speaker="SPK-A")]
    items = [
        item(
            "ITM-1",
            "跟进续约事宜。",
            [("SEG-1", "由运营组跟进续约事宜")],
            itype="action_item",
            owner="SPK-B",
        )
    ]
    result = verify(items, segments)
    assert "OWNER_NOT_IN_SEGMENT" in rules_of(result)
    issue = next(i for i in result.issues if i.rule == "OWNER_NOT_IN_SEGMENT")
    assert issue.severity == "warn"


def test_owner_in_segment_passes() -> None:
    segments = [seg("SEG-1", "由运营组跟进续约事宜。", speaker="SPK-A")]
    items = [
        item(
            "ITM-1",
            "跟进续约事宜。",
            [("SEG-1", "由运营组跟进续约事宜")],
            itype="action_item",
            owner="SPK-A",
        )
    ]
    result = verify(items, segments)
    assert "OWNER_NOT_IN_SEGMENT" not in rules_of(result)


def test_owner_rule_applies_only_to_action_items() -> None:
    segments = [seg("SEG-1", "普通要点陈述。", speaker="SPK-A")]
    items = [
        item("ITM-1", "普通要点陈述。", [("SEG-1", "普通要点陈述")], itype="point", owner="SPK-B")
    ]
    result = verify(items, segments)
    assert "OWNER_NOT_IN_SEGMENT" not in rules_of(result)


# ---------------------------------------------- AC4: calibration numbers

def _run_evaluation(threshold: float) -> dict:
    sys.path.insert(0, str(ROOT / "calibration"))
    import calibrate  # noqa: E402

    data = json.loads(FIXTURES.read_text(encoding="utf-8"))
    return calibrate.evaluate(threshold, data["pairs"])


def test_ac4_calibration_report_numbers() -> None:
    """AC4: the report states how many of the 20 fabricated negatives were
    caught and how many of the 20 positives were false-flagged."""
    row = _run_evaluation(DEFAULT_THRESHOLD)
    assert row["fabricated_caught"] == 20
    assert row["fabricated_total"] == 20
    assert row["positive_false_flags"] == 0
    assert row["positive_total"] == 20
    assert row["recall"] == 1.0


def test_calibration_report_file_contains_selected_row() -> None:
    text = REPORT.read_text(encoding="utf-8")
    assert "选中阈值：t = 0.15" in text
    assert "| 0.15 | 20 | 0 |" in text  # caught 20/20, false flags 0/20


def test_fixture_count_20_positive_20_fabricated() -> None:
    data = json.loads(FIXTURES.read_text(encoding="utf-8"))
    labels = [p["label"] for p in data["pairs"]]
    assert labels.count("positive") == 20
    assert labels.count("fabricated") == 20
    assert len(data["pairs"]) == 40


# ---------------------------------------------- result shape / lint_issues

def test_to_lint_issues_shape() -> None:
    items = [item("ITM-1", "无引用。", [])]
    segments = [seg("SEG-1", "无引用。")]
    result = verify(items, segments)
    rows = result.to_lint_issues()
    assert rows and set(rows[0]) == {"rule", "severity", "item_id", "segment_id", "message"}


def test_verifier_only_marks_never_deletes() -> None:
    """The verifier marks problems; items/segments are returned unchanged
    and content still reaches human review (no removal, no I/O)."""
    segments = [seg("SEG-1", "原文段落内容。")]
    items = [item("ITM-1", "原文段落内容。", [("SEG-1", "原文段落内容")])]
    result = verify(items, segments)
    assert items[0].citations  # input not mutated / not deleted
    assert segments[0].text == "原文段落内容。"
    assert isinstance(result, VerifierResult)


def test_lint_issue_dataclass_defaults() -> None:
    issue = LintIssue(rule="X", severity="warn", item_id="i", segment_id=None, message="m")
    assert issue.to_dict()["segment_id"] is None

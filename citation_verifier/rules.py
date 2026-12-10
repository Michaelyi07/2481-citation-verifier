"""The five rules of CitationVerifier. Pure functions, zero I/O.

The verifier only marks problems (writes lint_issues); it never deletes
content — everything still reaches the human review queue.
"""

from __future__ import annotations

from typing import Optional

from .models import CitationCandidate, LintIssue, Segment, SummaryItem
from .normalize import normalize_whitespace, numeric_tokens, overlap_ratio


def check_evidence_quote(
    candidate: CitationCandidate, segment: Segment
) -> bool:
    """Rule ①: evidence_quote must be a substring of the segment's
    original text, compared after whitespace normalization."""
    return normalize_whitespace(candidate.evidence_quote) in normalize_whitespace(
        segment.text
    )


def citation_missing(
    item: SummaryItem, segments_by_id: dict[str, Segment]
) -> list[LintIssue]:
    """Rule ②: every point / resolution / action item / lead must carry
    segment_ids that all exist. An empty list errors as well.

    Note: an item left with zero SURVIVING citations after rule ① dropped
    all its quote candidates is reported by the pipeline (verifier.py),
    which appends a CITATION_MISSING error for that case.
    """
    issues: list[LintIssue] = []
    if not item.citations:
        issues.append(
            LintIssue(
                rule="CITATION_MISSING",
                severity="error",
                item_id=item.id,
                segment_id=None,
                message="no citations: segment_ids must be non-empty and all exist",
            )
        )
        return issues
    for cid in item.segment_ids:
        if cid not in segments_by_id:
            issues.append(
                LintIssue(
                    rule="CITATION_MISSING",
                    severity="error",
                    item_id=item.id,
                    segment_id=cid,
                    message=f"cited segment id does not exist: {cid}",
                )
            )
    return issues


def citation_weak(
    item: SummaryItem,
    cited_segments: list[Segment],
    threshold: float,
) -> Optional[LintIssue]:
    """Rule ③: char-bigram containment overlap between item text and the
    cited segments below threshold -> warn. >= threshold passes."""
    if not cited_segments:
        return None  # already covered by CITATION_MISSING
    ratio = overlap_ratio(item.text, [s.text for s in cited_segments])
    if ratio < threshold:
        return LintIssue(
            rule="CITATION_WEAK",
            severity="warn",
            item_id=item.id,
            segment_id=None,
            message=f"bigram overlap {ratio:.4f} below threshold {threshold}",
        )
    return None


def unsupported_number(
    item: SummaryItem, cited_segments: list[Segment]
) -> list[LintIssue]:
    """Rule ④: dates/numbers/percentages/amounts in the item text must
    appear verbatim in the cited segment text. No normalization: a token
    present only in the item (e.g. an amount the AI computed) errors.
    Note: verbatim means against the original text — whitespace is NOT
    removed for this rule (`15日` vs `15 日` count as different)."""
    issues: list[LintIssue] = []
    if not cited_segments:
        return issues  # already covered by CITATION_MISSING
    cited_text = "\n".join(s.text for s in cited_segments)
    for token in numeric_tokens(item.text):
        if token not in cited_text:
            issues.append(
                LintIssue(
                    rule="UNSUPPORTED_NUMBER",
                    severity="error",
                    item_id=item.id,
                    segment_id=None,
                    message=f"numeric literal not found verbatim in cited segments: {token}",
                )
            )
    return issues


def owner_not_in_segment(
    item: SummaryItem, cited_segments: list[Segment]
) -> Optional[LintIssue]:
    """Rule ⑤: an action item whose owner_code is not among the cited
    segments' speaker codes -> warn. Skipped when owner_code is unset."""
    if item.item_type != "action_item" or item.owner_code is None:
        return None
    if not cited_segments:
        return None  # already covered by CITATION_MISSING
    speakers = {s.speaker_code for s in cited_segments}
    if item.owner_code not in speakers:
        return LintIssue(
            rule="OWNER_NOT_IN_SEGMENT",
            severity="warn",
            item_id=item.id,
            segment_id=None,
            message=f"owner_code {item.owner_code} not among cited segments' speaker codes",
        )
    return None

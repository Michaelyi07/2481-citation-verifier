"""CitationVerifier entry point.

Pipeline order (run before a summary enters the review queue):

  Stage 1 (rule ①): drop citation candidates whose evidence_quote is not
    a whitespace-normalized substring of the cited segment; count drops.
    An item left with zero surviving citations is then reported by rule ②.
  Stage 2: rules ②③④⑤ on the surviving citations. Results go into
    lint_issues; content is only marked, never deleted.

Pure functions, zero I/O, standard library only.
"""

from __future__ import annotations

from .config import DEFAULT_THRESHOLD
from .models import LintIssue, Segment, SummaryItem, VerifierResult
from .normalize import numeric_tokens, overlap_ratio  # re-exported for tests
from .rules import (
    check_evidence_quote,
    citation_missing,
    citation_weak,
    owner_not_in_segment,
    unsupported_number,
)

__all__ = [
    "verify",
    "verify_summary",
    "check_evidence_quote",
    "numeric_tokens",
    "overlap_ratio",
    "DEFAULT_THRESHOLD",
    "Segment",
    "SummaryItem",
    "VerifierResult",
]


def verify(
    items: list[SummaryItem],
    segments: list[Segment],
    threshold: float = DEFAULT_THRESHOLD,
) -> VerifierResult:
    """Run all five rules over the summary items. Returns issues for the
    lint_issues table plus the dropped-candidate counter."""
    segments_by_id = {s.id: s for s in segments}
    result = VerifierResult(checked_items=len(items))

    # Stage 1 — rule ①: drop invalid quote candidates, count them.
    surviving: list[tuple[SummaryItem, list[Segment]]] = []
    for item in items:
        kept: list[Segment] = []
        for cand in item.citations:
            seg = segments_by_id.get(cand.segment_id)
            if seg is None:
                # unknown id: nothing to compare the quote against; the
                # candidate is ignored here and reported as an error by
                # rule ② (CITATION_MISSING) — not counted in the rule ①
                # drop counter, which tracks quote-substring failures only
                continue
            if check_evidence_quote(cand, seg):
                kept.append(seg)
            else:
                result.dropped_candidates += 1
        # de-duplicate segments by id when several candidates cite the same one
        dedup: dict[str, Segment] = {}
        for seg in kept:
            dedup.setdefault(seg.id, seg)
        surviving.append((item, list(dedup.values())))

    # Stage 2 — rules ②③④⑤
    for item, cited in surviving:
        issues = citation_missing(item, segments_by_id)
        if not cited:
            # item left with zero surviving citations after rule ①:
            # from the review queue's perspective it has no valid citation
            issues.append(
                LintIssue(
                    rule="CITATION_MISSING",
                    severity="error",
                    item_id=item.id,
                    segment_id=None,
                    message="no surviving citations after evidence_quote check",
                )
            )
        result.issues.extend(issues)
        if cited:
            # rules ③④⑤ compare against surviving cited segments only
            weak = citation_weak(item, cited, threshold)
            if weak:
                result.issues.append(weak)
            result.issues.extend(unsupported_number(item, cited))
            own = owner_not_in_segment(item, cited)
            if own:
                result.issues.append(own)

    return result


def verify_summary(
    items: list[SummaryItem],
    segments: list[Segment],
    threshold: float = DEFAULT_THRESHOLD,
) -> VerifierResult:
    """Alias kept for readability at the integration point (see README)."""
    return verify(items, segments, threshold)

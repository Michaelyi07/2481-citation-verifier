"""CitationVerifier — five-rule citation verifier for AI meeting summaries.

Runs before a summary enters the review queue; results go to lint_issues.
Marks problems only, never deletes content. Pure functions, zero I/O,
standard library only (Python 3.11+).

Rules (ticket verbatim):
  ① evidence_quote must be a whitespace-normalized substring of the cited
    segment's original text; failing candidates are dropped and counted.
  ② every point / resolution / action item / lead must carry segment_ids
    that all exist -> error CITATION_MISSING.
  ③ char-bigram overlap between item text and cited segments below
    threshold (default 0.15, configurable) -> warn CITATION_WEAK.
  ④ dates/numbers/percentages/amounts in the item must appear verbatim in
    the cited segment text -> error UNSUPPORTED_NUMBER (no normalization).
  ⑤ an action item whose owner_code is not among the cited segments'
    speaker codes -> warn OWNER_NOT_IN_SEGMENT.
"""

from .config import DEFAULT_THRESHOLD, ITEM_TYPES
from .models import CitationCandidate, LintIssue, Segment, SummaryItem, VerifierResult
from .verifier import verify, verify_summary, check_evidence_quote

__all__ = [
    "CitationCandidate",
    "Segment",
    "SummaryItem",
    "LintIssue",
    "VerifierResult",
    "verify",
    "verify_summary",
    "check_evidence_quote",
    "DEFAULT_THRESHOLD",
    "ITEM_TYPES",
]
__version__ = "1.0.0"

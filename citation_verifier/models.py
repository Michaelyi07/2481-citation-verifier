"""Data models for CitationVerifier.

Field names follow the ticket verbatim: evidence_quote, segment_ids,
owner_code, speaker_code, lint_issues. Chinese item-type terms in the
ticket: 要点(point) / 决议(resolution) / 行动项(action_item) / 对接线索(lead).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional


@dataclass
class CitationCandidate:
    """A citation candidate extracted by the summarization stage.

    evidence_quote must be a substring of the cited segment's original
    text (compared after whitespace normalization); failing candidates
    are dropped and counted, never silently kept.
    """

    segment_id: str
    evidence_quote: str

    def to_dict(self) -> dict[str, Any]:
        return {"segment_id": self.segment_id, "evidence_quote": self.evidence_quote}


@dataclass
class Segment:
    """A transcript segment. speaker_code is the speaker code of the
    person who said it (None when the transcript does not attribute it)."""

    id: str
    text: str
    speaker_code: Optional[str] = None

    def to_dict(self) -> dict[str, Any]:
        return {"id": self.id, "text": self.text, "speaker_code": self.speaker_code}


@dataclass
class SummaryItem:
    """One entry of the meeting summary: 要点(point) / 决议(resolution) /
    行动项(action_item) / 对接线索(lead)."""

    id: str
    item_type: str  # "point" | "resolution" | "action_item" | "lead"
    text: str
    citations: list[CitationCandidate] = field(default_factory=list)
    owner_code: Optional[str] = None  # action items only

    def __post_init__(self) -> None:
        # the ticket defines exactly four item types; reject unknown values
        # loudly instead of silently skipping rules for them
        from .config import ITEM_TYPES

        if self.item_type not in ITEM_TYPES:
            raise ValueError(
                f"unknown item_type {self.item_type!r}; expected one of {ITEM_TYPES}"
            )

    @property
    def segment_ids(self) -> list[str]:
        return [c.segment_id for c in self.citations]

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "item_type": self.item_type,
            "text": self.text,
            "citations": [c.to_dict() for c in self.citations],
            "owner_code": self.owner_code,
        }


@dataclass
class LintIssue:
    """One problem marker. The verifier only marks problems; content still
    reaches the human review queue and is never deleted or sent out."""

    rule: str
    severity: str  # "error" | "warn"
    item_id: str
    segment_id: Optional[str]
    message: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "rule": self.rule,
            "severity": self.severity,
            "item_id": self.item_id,
            "segment_id": self.segment_id,
            "message": self.message,
        }


@dataclass
class VerifierResult:
    """Aggregate result: lint issues plus the dropped-quote counter from
    rule ①. issues maps 1:1 to rows of the lint_issues table."""

    issues: list[LintIssue] = field(default_factory=list)
    dropped_candidates: int = 0
    checked_items: int = 0

    @property
    def flagged(self) -> bool:
        return bool(self.issues)

    def to_lint_issues(self) -> list[dict[str, Any]]:
        """Rows ready to be written into the lint_issues table."""
        return [i.to_dict() for i in self.issues]

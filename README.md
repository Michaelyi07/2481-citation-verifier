# CitationVerifier

Five-rule citation verifier for AI meeting summaries: runs before a summary
enters the review queue, writes problems to `lint_issues`, and marks issues
only — content is never deleted and still reaches human review. The
verifier lowers fabrication; it does not adjudicate.

Pure functions, zero I/O, Python 3.11+ standard library only. All fixtures
and calibration pairs are fictional; no real personal or enterprise
information; no client name.

## Rules (ticket verbatim)

| # | Rule | Issue | Severity |
|---|---|---|---|
| ① | `evidence_quote` must be a substring of the cited segment's original text, compared after whitespace normalization; failing candidates are dropped and counted | drop counter (`dropped_candidates`) | — |
| ② | every point / resolution / action item / lead must carry `segment_ids` that all exist (empty list errors as well) | `CITATION_MISSING` | error |
| ③ | char-bigram containment overlap between item text and cited segments below threshold (default **0.15**, configurable) | `CITATION_WEAK` | warn |
| ④ | dates / numbers / percentages / amounts in the item must appear verbatim in the cited segment text (no number normalization: `15日` vs `15 日`, `2026-03-01` vs `2026/3/1` count as different) | `UNSUPPORTED_NUMBER` | error |
| ⑤ | an action item whose `owner_code` is not among the cited segments' speaker codes | `OWNER_NOT_IN_SEGMENT` | warn |

An item whose candidates are all dropped by rule ① has no surviving
citation and is reported by rule ②.

## Layout

| Path | Content |
|---|---|
| `citation_verifier/` | verifier package: `models.py` (Segment / SummaryItem / CitationCandidate / LintIssue / VerifierResult), `normalize.py` (whitespace normalization, char bigrams, numeric-token regex), `rules.py` (five rules), `verifier.py` (pipeline), `config.py` (`DEFAULT_THRESHOLD = 0.15`) |
| `calibration/fixtures.json` | 40 fictional item–segment pairs (20 positive / 20 fabricated) |
| `calibration/calibrate.py` | grid `t = i/20`, i = 0..20; precision/recall/F1 per point; selection = recall-first, then highest F1 (ties → higher threshold) |
| `report/calibration_report.md` | calibration report with the full grid table |
| `tests/test_verifier.py` | unit tests (28) |
| `verify_gates.py` | per-AC mechanical gates (exit 0 = all pass) |
| `evidence/` | captured real command outputs (paths desynchronized) |

## Integration point (stub per ticket 【依赖】)

The summary pipeline calls the verifier before enqueue and writes the
result rows into `lint_issues`:

```python
from citation_verifier import Segment, SummaryItem, verify

result = verify(summary_items, segments)          # threshold=0.15 default
for row in result.to_lint_issues():               # rows for the lint_issues table
    lint_issues_repo.insert(row)                  # <- swap in the real DAO here
enqueue(summary)                                  # content still goes to review
# result.dropped_candidates -> dropped-quote counter from rule ①
```

`lint_issues` row shape: `{rule, severity, item_id, segment_id, message}`.
`SummaryItem.item_type` is one of `point / resolution / action_item / lead`
(要点 / 决议 / 行动项 / 对接线索). The verifier itself performs no I/O and
does not enqueue or delete anything.

## Design decisions (口径说明)

- **Overlap metric (rule ③)**: containment — `|bigrams(item) ∩ bigrams(cited segments)| / |bigrams(item)|` over whitespace-normalized text; `0.0` when the item has no bigrams. `overlap >= threshold` passes.
- **Verbatim policy (rule ④)**: tokens are matched against the segment original text without whitespace removal — rule ①'s normalization applies to quote containment only. A number appearing only in the item is treated as an AI-computed amount and errors (the AI computes no amounts).
- **Threshold calibration**: t = 0.15 is the ticket default; the grid run confirms it is the unique optimal point (see report: t = 0.10 recall 0.90, t = 0.20 precision 0.9524, t = 0.15 → 20/20 fabricated caught, 0/20 positives false-flagged, F1 = 1.0). The selected value is written back as `DEFAULT_THRESHOLD` in `citation_verifier/config.py` with a comment referencing the report row.
- **Boundary fixtures in tests**: exact overlap values are engineered with a 101-distinct-char alphabet (100 distinct item bigrams; the segment keeps a prefix covering exactly k shared bigrams), so 14/15/16 shared bigrams yield exactly 0.14 / 0.15 / 0.16.

## Running

Requirements: Python 3.11+ (no third-party packages). pytest for the test suite.

```bash
python -m pytest -v              # unit tests
python verify_gates.py           # per-AC mechanical gates (exit 0 = all pass)
python calibration/calibrate.py  # re-run the threshold grid calibration
```

## Verification record (real run, 2026-12-10)

Environment: Windows (win32), Python 3.13.14, pytest 9.2.0, dedicated venv.

`python -m pytest -v` (full log: `evidence/pytest_output.txt`):

```
============================= test session starts =============================
platform win32 -- Python 3.13.14, pytest-9.2.0, pluggy-1.7.0 -- <venv-python>
rootdir: <repo-root>
configfile: pytest.ini
testpaths: tests
collected 28 items

tests/test_verifier.py::test_ac1_citation_missing PASSED                 [  3%]
tests/test_verifier.py::test_ac1_empty_segment_ids PASSED                [  7%]
tests/test_verifier.py::test_ac1_all_candidates_dropped_leads_to_missing PASSED [ 10%]
tests/test_verifier.py::test_ac2_unsupported_number PASSED               [ 14%]
tests/test_verifier.py::test_ac2_date_written_differently_errors PASSED  [ 17%]
tests/test_verifier.py::test_ac2_whitespace_number_variant_errors PASSED [ 21%]
tests/test_verifier.py::test_ac2_fabricated_amount_is_ai_computed PASSED [ 25%]
tests/test_verifier.py::test_ac2_matching_number_passes PASSED           [ 28%]
tests/test_verifier.py::test_numeric_tokens_extraction PASSED            [ 32%]
tests/test_verifier.py::test_ac3_quote_candidate_dropped_and_counted PASSED [ 35%]
tests/test_verifier.py::test_quote_differing_only_in_whitespace_passes PASSED [ 39%]
tests/test_verifier.py::test_quote_one_altered_character_fails_and_counter_increments PASSED [ 42%]
tests/test_verifier.py::test_ac3_two_invalid_candidates_counter_is_two PASSED [ 46%]
tests/test_verifier.py::test_citation_weak_boundary_0_14_warns PASSED    [ 50%]
tests/test_verifier.py::test_citation_weak_boundary_0_15_passes PASSED   [ 53%]
tests/test_verifier.py::test_citation_weak_boundary_0_16_passes PASSED   [ 57%]
tests/test_verifier.py::test_threshold_is_configurable PASSED            [ 60%]
tests/test_verifier.py::test_default_threshold_constant PASSED           [ 64%]
tests/test_verifier.py::test_overlap_ratio_exact_values PASSED           [ 67%]
tests/test_verifier.py::test_owner_not_in_segment_warns PASSED           [ 71%]
tests/test_verifier.py::test_owner_in_segment_passes PASSED              [ 75%]
tests/test_verifier.py::test_owner_rule_applies_only_to_action_items PASSED [ 78%]
tests/test_verifier.py::test_ac4_calibration_report_numbers PASSED       [ 82%]
tests/test_verifier.py::test_calibration_report_file_contains_selected_row PASSED [ 85%]
tests/test_verifier.py::test_fixture_count_20_positive_20_fabricated PASSED [ 89%]
tests/test_verifier.py::test_to_lint_issues_shape PASSED                 [ 92%]
tests/test_verifier.py::test_verifier_only_marks_never_deletes PASSED    [ 96%]
tests/test_verifier.py::test_lint_issue_dataclass_defaults PASSED        [100%]

============================= 28 passed in 0.17s ==============================
```

`python verify_gates.py` (full log: `evidence/gates_output.txt`):

```
============================================================
[PASS] AC1 citation_missing
       nonexistent segment id -> error CITATION_MISSING
[PASS] AC1b empty segment_ids
       empty citations -> error CITATION_MISSING
[PASS] AC2 unsupported_number
       fabricated number -> error UNSUPPORTED_NUMBER
[PASS] AC3 quote drop + counter
       dropped_candidates=1 (expected 1)
[PASS] boundary 0.14/0.15/0.16
       0.14 warns=True, 0.15 warns=False (>= passes), 0.16 warns=False
[PASS] AC4 calibration numbers
       t=0.15: fabricated caught 20/20, positive false flags 0/20
[PASS] fixtures 20/20
       total=40, positive=20, fabricated=20
[PASS] overlap harness exact 0.15
       15 shared / 100 item bigrams == 0.15 exactly
============================================================
ALL GATES: PASS
```

`python calibration/calibrate.py` (log: `evidence/calibrate_output.txt`):

```
selected t=0.15  caught=20/20  false_flags=0/20  f1=1.0000
report written: report\calibration_report.md
```

## Exclusions (per ticket scope)

Summary generation itself, the review-queue UI, real data, other tickets.

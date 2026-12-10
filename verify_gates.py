# -*- coding: utf-8 -*-
"""verify_gates.py — per-gate mechanical verification (exit 0 = all pass).

Gates map 1:1 to the ticket acceptance criteria (mechanism-level checks,
not existence claims). Run: python verify_gates.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from citation_verifier import (  # noqa: E402
    CitationCandidate,
    DEFAULT_THRESHOLD,
    Segment,
    SummaryItem,
    verify,
)
from citation_verifier.normalize import overlap_ratio  # noqa: E402

results: list[tuple[str, bool, str]] = []


def gate(name: str, ok: bool, detail: str) -> None:
    results.append((name, ok, detail))


def boundary_pair(shared: int):
    alphabet = "".join(chr(0x4E00 + i) for i in range(101))
    pad = "".join(chr(0x9FA5 + i) for i in range(30))
    text = alphabet
    segment = alphabet[: shared + 1] + pad
    items = [SummaryItem("ITM-B", "point", text, [CitationCandidate("SEG-B", segment)])]
    return items, [Segment("SEG-B", segment)]


def main() -> None:
    # AC1: segment_ids pointing to nonexistent segment -> error CITATION_MISSING
    r = verify(
        [SummaryItem("ITM-1", "point", "要点内容。", [CitationCandidate("SEG-NOPE", "要点内容")])],
        [Segment("SEG-1", "要点内容。")],
    )
    m = [i for i in r.issues if i.rule == "CITATION_MISSING"]
    gate("AC1 citation_missing", bool(m) and m[0].severity == "error",
         "nonexistent segment id -> error CITATION_MISSING" if m else "no issue produced")

    # AC1b: empty citations -> error
    r2 = verify([SummaryItem("ITM-2", "point", "无引用要点。", [])], [Segment("SEG-1", "无引用要点。")])
    gate("AC1b empty segment_ids", any(i.rule == "CITATION_MISSING" and i.severity == "error" for i in r2.issues),
         "empty citations -> error CITATION_MISSING")

    # AC2: number absent from cited segment -> error UNSUPPORTED_NUMBER
    r3 = verify(
        [SummaryItem("ITM-3", "point", "本月新增会员企业15家。", [CitationCandidate("SEG-1", "本月新增会员企业12家。")])],
        [Segment("SEG-1", "本月新增会员企业12家。")],
    )
    n = [i for i in r3.issues if i.rule == "UNSUPPORTED_NUMBER"]
    gate("AC2 unsupported_number", bool(n) and n[0].severity == "error",
         "fabricated number -> error UNSUPPORTED_NUMBER")

    # AC3: non-substring evidence_quote candidate dropped, counter +1
    r4 = verify(
        [SummaryItem("ITM-4", "point", "参观接待情况。", [CitationCandidate("SEG-1", "本周接待了10批次参观")])],
        [Segment("SEG-1", "本周共接待9批次参观。")],
    )
    gate("AC3 quote drop + counter", r4.dropped_candidates == 1,
         f"dropped_candidates={r4.dropped_candidates} (expected 1)")

    # boundary triple 0.14 warns / 0.15 passes / 0.16 passes at default threshold
    i14, s14 = boundary_pair(14)
    i15, s15 = boundary_pair(15)
    i16, s16 = boundary_pair(16)
    w14 = any(i.rule == "CITATION_WEAK" for i in verify(i14, s14, threshold=DEFAULT_THRESHOLD).issues)
    w15 = any(i.rule == "CITATION_WEAK" for i in verify(i15, s15, threshold=DEFAULT_THRESHOLD).issues)
    w16 = any(i.rule == "CITATION_WEAK" for i in verify(i16, s16, threshold=DEFAULT_THRESHOLD).issues)
    gate("boundary 0.14/0.15/0.16", w14 and not w15 and not w16,
         f"0.14 warns={w14}, 0.15 warns={w15} (>= passes), 0.16 warns={w16}")

    # AC4: calibration numbers (20 fabricated caught / 20 positives 0 false-flag)
    sys.path.insert(0, str(ROOT / "calibration"))
    import calibrate

    data = json.loads((ROOT / "calibration" / "fixtures.json").read_text(encoding="utf-8"))
    row = calibrate.evaluate(DEFAULT_THRESHOLD, data["pairs"])
    gate("AC4 calibration numbers",
         row["fabricated_caught"] == 20 and row["positive_false_flags"] == 0,
         f"t={DEFAULT_THRESHOLD}: fabricated caught {row['fabricated_caught']}/20, "
         f"positive false flags {row['positive_false_flags']}/20")

    # fixture count
    labels = [p["label"] for p in data["pairs"]]
    gate("fixtures 20/20", len(labels) == 40 and labels.count("positive") == 20 and labels.count("fabricated") == 20,
         f"total={len(labels)}, positive={labels.count('positive')}, fabricated={labels.count('fabricated')}")

    # sanity: overlap exactness of the boundary harness
    it, sg = boundary_pair(15)
    gate("overlap harness exact 0.15", overlap_ratio(it[0].text, [sg[0].text]) == 0.15,
         "15 shared / 100 item bigrams == 0.15 exactly")

    print("=" * 60)
    ok_all = True
    for name, ok, detail in results:
        ok_all = ok_all and ok
        print(f"[{'PASS' if ok else 'FAIL'}] {name}\n       {detail}")
    print("=" * 60)
    print("ALL GATES:", "PASS" if ok_all else "FAIL")
    sys.exit(0 if ok_all else 1)


if __name__ == "__main__":
    main()

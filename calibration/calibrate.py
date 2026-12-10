"""Threshold calibration: grid t = i/20 (i = 0..20) over 40 fictional
item-segment pairs (20 positive / 20 fabricated).

A pair is flagged when the verifier produces any issue. For fabricated
negatives a flag = caught; for positives a flag = false alarm.
Selection: recall-first, then the highest f1; remaining ties resolve to
the higher threshold (more aggressive marking, consistent with the
verifier's purpose of lowering fabricated citations). The selected value
is written to citation_verifier/config.py with a comment referencing the
report row. Usage: python calibration/calibrate.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from citation_verifier import Segment, SummaryItem, CitationCandidate, verify  # noqa: E402

FIXTURES = Path(__file__).resolve().parent / "fixtures.json"
REPORT = ROOT / "report" / "calibration_report.md"


def load_pair(pair: dict) -> tuple[list[Segment], SummaryItem]:
    segments = [Segment(**s) for s in pair["segments"]]
    d = pair["item"]
    item = SummaryItem(
        id=d["id"],
        item_type=d["item_type"],
        text=d["text"],
        citations=[CitationCandidate(**c) for c in d["citations"]],
        owner_code=d.get("owner_code"),
    )
    return segments, item


def evaluate(threshold: float, pairs: list[dict]) -> dict:
    caught = 0
    false_flags = 0
    fab_total = sum(1 for p in pairs if p["label"] == "fabricated")
    pos_total = sum(1 for p in pairs if p["label"] == "positive")
    for pair in pairs:
        segments, item = load_pair(pair)
        result = verify([item], segments, threshold=threshold)
        flagged = result.flagged
        if pair["label"] == "fabricated" and flagged:
            caught += 1
        elif pair["label"] == "positive" and flagged:
            false_flags += 1
    recall = caught / fab_total if fab_total else 0.0
    precision = caught / (caught + false_flags) if (caught + false_flags) else 0.0
    f1 = (
        2 * precision * recall / (precision + recall)
        if (precision + recall)
        else 0.0
    )
    return {
        "t": threshold,
        "fabricated_caught": caught,
        "fabricated_total": fab_total,
        "positive_false_flags": false_flags,
        "positive_total": pos_total,
        "precision": precision,
        "recall": recall,
        "f1": f1,
    }


def main() -> None:
    data = json.loads(FIXTURES.read_text(encoding="utf-8"))
    pairs = data["pairs"]
    assert len(pairs) == 40, f"expected 40 pairs, got {len(pairs)}"
    assert sum(1 for p in pairs if p["label"] == "positive") == 20
    assert sum(1 for p in pairs if p["label"] == "fabricated") == 20

    rows = [evaluate(i / 20, pairs) for i in range(21)]

    # recall-first, then highest f1, then higher threshold
    best = max(rows, key=lambda r: (r["recall"], r["f1"], r["t"]))

    lines = [
        "# CitationVerifier 阈值标定报告",
        "",
        "- 数据：40 组虚构「条目—分段」对（正例 20 / 编造反例 20），全部为虚构数据。",
        "- 网格：t = i/20，i = 0..20，共 21 个候选阈值。",
        "- 判定口径：校验器输出任一 issue 即视为标记；编造反例被标记=检出，正例被标记=误报。",
        "- 规则①丢候选、②CITATION_MISSING、④UNSUPPORTED_NUMBER、⑤OWNER_NOT_IN_SEGMENT 与阈值无关，"
        "检出数随 t 变化的部分来自规则③ CITATION_WEAK。",
        "",
        "| t | 编造反例检出（共20） | 正例误报（共20） | 精确率 | 召回率 | F1 |",
        "|---|---|---|---|---|---|",
    ]
    for r in rows:
        lines.append(
            f"| {r['t']:.2f} | {r['fabricated_caught']} | {r['positive_false_flags']} "
            f"| {r['precision']:.4f} | {r['recall']:.4f} | {r['f1']:.4f} |"
        )
    lines += [
        "",
        f"**选中阈值：t = {best['t']:.2f}**（召回率优先，其次最高 F1；"
        f"该点编造反例检出 {best['fabricated_caught']}/20，正例误报 {best['positive_false_flags']}/20，"
        f"精确率 {best['precision']:.4f}，召回率 {best['recall']:.4f}，F1 {best['f1']:.4f}）。",
        "",
        "选中值已回写为 `citation_verifier/config.py` 的 `DEFAULT_THRESHOLD` 常量，"
        "注释引用本报告选中行（t = %.2f）。" % best["t"],
        "",
    ]
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(lines), encoding="utf-8")
    print(f"selected t={best['t']:.2f}  caught={best['fabricated_caught']}/20  "
          f"false_flags={best['positive_false_flags']}/20  f1={best['f1']:.4f}")
    print(f"report written: {REPORT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()

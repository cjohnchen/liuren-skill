#!/usr/bin/env python3
"""剩余可评池筛选：排除已用、无盘、无结局、题面泄漏、污染与 MODEL 教学案。

用法：
  python3 scripts/pool_filter.py \
    --cases /data/xianren_blind/cases_clean.json \
    --batches /data/xianren_blind/batch* \
    --out /data/xianren_blind/remaining_evaluable.json
"""
import argparse
import glob
import json
import os
import re
from collections import Counter, defaultdict

MODEL_RE = re.compile(r"模范|作业|示范|教案式")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cases", default="/data/xianren_blind/cases_clean.json")
    ap.add_argument("--batches", nargs="+", default=["/data/xianren_blind/batch*"])
    ap.add_argument("--out", default="/data/xianren_blind/remaining_evaluable.json")
    args = ap.parse_args()

    cases = json.load(open(args.cases, encoding="utf-8"))
    key_files = []
    for pat in args.batches:
        key_files.extend(glob.glob(os.path.join(pat, "keys.json")))
    used = set()
    batch_labels = []
    for f in sorted(key_files):
        label = os.path.basename(os.path.dirname(f))
        batch_labels.append(label)
        for k in json.load(open(f, encoding="utf-8")):
            used.add(k["no"])

    remaining = [c for c in cases if c["no"] not in used]
    evaluable = []
    excluded = []
    reason_counts = Counter()
    for c in remaining:
        reasons = []
        if c.get("polluted"):
            reasons.append("polluted")
        if not c.get("pan_ok"):
            reasons.append("pan_ok=false")
        if c.get("leak_in_q"):
            reasons.append("leak_in_q")
        if not c.get("has_ans"):
            reasons.append("has_ans=false")
        if MODEL_RE.search(c.get("ans") or ""):
            reasons.append("model")
        if reasons:
            excluded.append({
                "no": c["no"], "cat": c.get("cat"), "q": c.get("q"),
                "reasons": reasons,
            })
            for r in reasons:
                reason_counts[r] += 1
        else:
            evaluable.append(c)

    g = defaultdict(list)
    for c in evaluable:
        g[(c.get("day"), c.get("jiang"), c.get("shi"))].append(c["no"])
    dup_groups = [v for v in g.values() if len(v) > 1]

    meta = {
        "source": os.path.basename(args.cases),
        "total_clean": len(cases),
        "used_batches": batch_labels,
        "used_batch1_8": len(used),
        "remaining_after_used": len(remaining),
        "criteria": "not used AND pan_ok AND has_ans AND NOT leak_in_q AND NOT polluted AND NOT MODEL",
        "model_regex": "模范|作业|示范|教案式",
        "evaluable_count": len(evaluable),
        "excluded_count": len(excluded),
        "excluded_by_reason": dict(reason_counts),
        "chart_duplicate_groups": dup_groups,
    }
    json.dump({"meta": meta, "cases": evaluable, "excluded": excluded},
              open(args.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(meta, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()

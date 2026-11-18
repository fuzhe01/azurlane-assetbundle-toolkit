# -*- coding: utf-8 -*-
"""待办 3 深挖：为什么某些模型的真源行被大面积丢弃。

LOST 只有 12 条，但深挖发现 `yilishabai_6` 页面仅 2 行、`geliqiya_2` 仅 3 行，
而真源远不止。这不是"丢 1 行"，是"整个模型几乎没进产物"。

本脚本量化：每个模型 真源行数 vs 页面行数，找出丢失率异常的模型。

用法：py -3 scripts/diag/audit_model_row_coverage.py
"""
import json
import os
import sys
from collections import defaultdict

ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.stdout.reconfigure(encoding="utf-8")

SRC = os.path.join(ROOT, "inputs", "azdata", "ship_l2d.json")
MAP = os.path.join(ROOT, "Output", "gallery_v2", "ship_l2d_map.json")
SKIN = os.path.join(ROOT, "inputs", "azdata", "ship_skin_template.json")


def main():
    src = json.load(open(SRC, encoding="utf-8"))
    mp = json.load(open(MAP, encoding="utf-8"))

    skin_to_model = {}
    for k, v in json.load(open(SKIN, encoding="utf-8")).items():
        if isinstance(v, dict):
            p = str(v.get("painting") or "").strip()
            if p:
                skin_to_model[str(k)] = p

    src_cnt = defaultdict(int)
    for r in src.values():
        if not isinstance(r, dict):
            continue
        m = skin_to_model.get(str(r.get("ship_skin_id")))
        if m:
            src_cnt[m] += 1

    rows = []
    for m in sorted(set(list(src_cnt) + list(mp))):
        s = src_cnt.get(m, 0)
        p = len(mp.get(m, []))
        if s == 0 and p == 0:
            continue
        rows.append((m, s, p, (p / s) if s else None))

    print("模型数 : %d" % len(rows))
    print()

    # 分类
    miss = [r for r in rows if r[1] > 0 and r[2] == 0]
    severe = [r for r in rows if r[1] > 0 and r[2] > 0 and r[2] / r[1] < 0.5]
    mild = [r for r in rows if r[1] > 0 and r[2] > 0 and 0.5 <= r[2] / r[1] < 0.95]
    ok = [r for r in rows if r[1] > 0 and r[2] / r[1] >= 0.95]

    print("=== 覆盖率分类 ===")
    print("  真源有行、页面 0 行（完全丢失）    : %d" % len(miss))
    print("  覆盖率 < 50%%（大面积丢失）        : %d" % len(severe))
    print("  覆盖率 50~95%%                     : %d" % len(mild))
    print("  覆盖率 ≥ 95%%                      : %d" % len(ok))

    for label, grp in (("完全丢失", miss), ("<50%", severe), ("50~95%", mild)):
        if not grp:
            continue
        print()
        print("=== %s（%d 个）===" % (label, len(grp)))
        grp.sort(key=lambda x: -(x[1] - x[2]))
        for m, s, p, r in grp[:25]:
            print("  %-22s 真源 %3d 行 → 页面 %3d 行  覆盖 %s"
                  % (m, s, p, ("%.0f%%" % (r * 100)) if r is not None else "-"))

    out = os.path.join(ROOT, ".diag", "audit_model_coverage.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump([{"model": m, "src": s, "page": p, "ratio": r}
                   for m, s, p, r in rows], f, ensure_ascii=False, indent=2)
    print()
    print("written:", out)


if __name__ == "__main__":
    main()
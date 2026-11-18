# -*- coding: utf-8 -*-
"""全库审计：真源 ship_l2d.json 的每一行，在页面 ship_l2d_map.json 里是否都有对应。

## 为什么要做
`ougen_8` 的分屏参数页面用了 `Param373`（moc3 里猜的），
而真源配置表写的是 `MoveCamera`。一个漏掉通常不是孤例。

## 审计什么
逐行比对「真源行」与「页面行」的关键语义字段：
    draw_able_name / parameter / offset_x / offset_y / range / start_value / revert / parts_data
按 (skin 行 id) 或 (draw 名) 配对，找出：
    LOST    真源有、页面无
    CHANGED 两边都有但关键字段不同
    GAINED  页面有、真源无（来自哪？）

用法：py -3 scripts/diag/audit_l2d_map_vs_source.py [--detail]
"""
import argparse
import json
import os
import sys
from collections import defaultdict

ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.stdout.reconfigure(encoding="utf-8")

SRC = os.path.join(ROOT, "inputs", "azdata", "ship_l2d.json")
MAP = os.path.join(ROOT, "Output", "gallery_v2", "ship_l2d_map.json")
SKIN = os.path.join(ROOT, "inputs", "azdata", "ship_skin_template.json")
IDX = os.path.join(ROOT, "Output", "gallery_v2", "index.json")

# 关键语义字段（决定行为）
KEY_FIELDS = ["offset_x", "offset_y", "range", "start_value", "revert",
              "parts_data", "drag_direct", "mode", "range_abs", "ignore_action"]


def norm(v):
    """归一化比较用。空字符串 / None / 0 的差别对行为有影响，不合并。"""
    if isinstance(v, dict):
        return json.dumps(v, sort_keys=True, ensure_ascii=False)
    if isinstance(v, list):
        return json.dumps(v, ensure_ascii=False)
    return v


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--detail", action="store_true")
    a = ap.parse_args()

    src = json.load(open(SRC, encoding="utf-8"))
    mp = json.load(open(MAP, encoding="utf-8"))

    src_rows = [v for v in src.values() if isinstance(v, dict)]
    print("真源行数 : %d" % len(src_rows))
    print("页面行数 : %d（%d 个模型）" % (sum(len(v) for v in mp.values()), len(mp)))

    # 真源：按 skin 分组，key = (skin_id, draw_name)
    src_by = defaultdict(list)
    for r in src_rows:
        k = (r.get("ship_skin_id"), str(r.get("draw_able_name") or ""))
        src_by[k].append(r)

    # 页面：模型名 → row 列表。模型名与 skin_id 的对应要靠 index.json / 命名约定
    # 页面 row 里有 id（= 真源行 id），这是最可靠的配对键
    page_by_id = {}
    page_by_k = defaultdict(list)
    for model, rows in mp.items():
        for r in rows:
            rid = r.get("id")
            if rid:
                page_by_id[rid] = (model, r)
            k = (model, str(r.get("draw") or ""))
            page_by_k[k].append(r)

    print("页面带 id 的行 : %d" % len(page_by_id))
    print("真源带 id 的行 : %d" % len([r for r in src_rows if r.get("id")]))

    # ---- 用 id 配对（最可靠） ----
    src_ids = {r.get("id") for r in src_rows if r.get("id")}
    page_ids = set(page_by_id)
    lost = sorted(src_ids - page_ids)
    gained = sorted(page_ids - src_ids)
    print()
    print("=== 按 id 配对 ===")
    print("真源有、页面无 (LOST)   : %d" % len(lost))
    print("页面有、真源无 (GAINED) : %d" % len(gained))

    # ---- 两边都有的，比字段 ----
    both = sorted(src_ids & page_ids)
    changed = []
    for rid in both:
        s = next(r for r in src_rows if r.get("id") == rid)
        _, p = page_by_id[rid]
        diffs = {}
        for f in KEY_FIELDS:
            sv = norm(s.get(f))
            pv = norm(p.get(f))
            # 页面用 action/param 表达 parameter
            if f == "parameter":
                continue
            if sv != pv:
                diffs[f] = [sv, pv]
        # parameter 名单独比
        s_par = str(s.get("parameter") or "")
        p_par = str(p.get("param") or "")
        if s_par != p_par:
            diffs["parameter"] = [s_par, p_par]
        if diffs:
            changed.append({"id": rid, "model": page_by_id[rid][0],
                            "draw": p.get("draw"), "diffs": diffs})

    print()
    print("=== 字段差异 ===")
    print("两边都有但关键字段不同 : %d" % len(changed))
    # 按差异字段统计
    from collections import Counter
    fc = Counter()
    for c in changed:
        for f in c["diffs"]:
            fc[f] += 1
    print("按字段统计:", dict(fc.most_common()))

    if a.detail:
        print()
        print("--- LOST 明细（前 30）---")
        for rid in lost[:30]:
            s = next(r for r in src_rows if r.get("id") == rid)
            print("  id=%s skin=%s draw=%s param=%s" % (
                rid, s.get("ship_skin_id"), s.get("draw_able_name"),
                s.get("parameter")))
        print()
        print("--- parameter 名不同 明细（前 30）---")
        n = 0
        for c in changed:
            if "parameter" in c["diffs"]:
                print("  %-16s %-14s 真源=%r 页面=%r" % (
                    c["model"], c["draw"],
                    c["diffs"]["parameter"][0], c["diffs"]["parameter"][1]))
                n += 1
                if n >= 30:
                    break

    out = os.path.join(ROOT, ".diag", "audit_map_vs_source.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"lost": lost, "gained": gained,
                   "changed": changed[:500]}, f, ensure_ascii=False, indent=2)
    print()
    print("written:", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
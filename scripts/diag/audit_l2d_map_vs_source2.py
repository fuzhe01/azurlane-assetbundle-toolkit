# -*- coding: utf-8 -*-
"""全库审计 v2：归一化后比对，消掉"空 vs 0 vs 空串"这类格式噪声。

v1 的问题：`parts_data: 3779` / `offset_x: 3715` 全是格式差异
（真源 `""` / `[]` vs 页面 `null` / `0`），把真差异埋掉了。

v2 归一化规则（对**行为**无影响才算等价）：
    空串 / None / 0        → 在某些字段等价，在另一些不等价（逐字段决定）
    offset_x: 0 vs None    → **等价**（都不产生位移）
    parts_data: "" vs None → **等价**（都无吸附档位）
    range: [0,1] vs None   → **不等价**（有 range 才有夹紧）

用法：py -3 scripts/diag/audit_l2d_map_vs_source2.py [--detail]
"""
import argparse
import json
import os
import sys
from collections import Counter, defaultdict

ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.stdout.reconfigure(encoding="utf-8")

SRC = os.path.join(ROOT, "inputs", "azdata", "ship_l2d.json")
MAP = os.path.join(ROOT, "Output", "gallery_v2", "ship_l2d_map.json")


def is_blank(v):
    return v is None or v == "" or v == [] or v == {}


def num(v, default=0.0):
    if is_blank(v):
        return default
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def parts_norm(v):
    """parts_data → tuple of parts，空 = ()"""
    if is_blank(v):
        return ()
    if isinstance(v, dict):
        p = v.get("parts")
        if isinstance(p, list):
            return tuple(round(num(x), 4) for x in p)
        return ()
    return ()


def range_norm(v):
    if is_blank(v):
        return None
    if isinstance(v, list) and len(v) >= 2:
        return (round(num(v[0]), 4), round(num(v[1]), 4))
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--detail", action="store_true")
    ap.add_argument("--limit", type=int, default=40)
    a = ap.parse_args()

    src = json.load(open(SRC, encoding="utf-8"))
    mp = json.load(open(MAP, encoding="utf-8"))

    src_rows = [v for v in src.values() if isinstance(v, dict)]
    page_by_id = {}
    for model, rows in mp.items():
        for r in rows:
            if r.get("id"):
                page_by_id[r["id"]] = (model, r)

    src_ids = {r.get("id") for r in src_rows if r.get("id")}
    page_ids = set(page_by_id)

    lost = sorted(src_ids - page_ids)
    gained = sorted(page_ids - src_ids)
    both = sorted(src_ids & page_ids)

    print("真源 %d 行 / 页面 %d 行（带 id %d）"
          % (len(src_rows), sum(len(v) for v in mp.values()), len(page_by_id)))
    print()
    print("LOST（真源有、页面无）  : %d" % len(lost))
    print("GAINED（页面有、真源无）: %d" % len(gained))

    changed = defaultdict(list)
    for rid in both:
        s = next(r for r in src_rows if r.get("id") == rid)
        model, p = page_by_id[rid]

        # 1) parameter 名
        s_par = str(s.get("parameter") or "").strip()
        p_par = str(p.get("param") or "").strip()
        if s_par != p_par:
            changed["parameter"].append(
                {"id": rid, "model": model, "draw": p.get("draw"),
                 "src": s_par, "page": p_par})

        # 2) offset
        for f in ("offset_x", "offset_y"):
            if abs(num(s.get(f)) - num(p.get(f))) > 1e-6:
                changed[f].append(
                    {"id": rid, "model": model, "draw": p.get("draw"),
                     "src": s.get(f), "page": p.get(f)})

        # 3) range
        if range_norm(s.get("range")) != range_norm(p.get("range")):
            changed["range"].append(
                {"id": rid, "model": model, "draw": p.get("draw"),
                 "src": s.get("range"), "page": p.get("range")})

        # 4) parts_data
        if parts_norm(s.get("parts_data")) != parts_norm(p.get("parts_data")):
            changed["parts_data"].append(
                {"id": rid, "model": model, "draw": p.get("draw"),
                 "src": s.get("parts_data"), "page": p.get("parts_data")})

        # 5) start_value
        if abs(num(s.get("start_value")) - num(p.get("start_value"))) > 1e-6:
            changed["start_value"].append(
                {"id": rid, "model": model, "draw": p.get("draw"),
                 "src": s.get("start_value"), "page": p.get("start_value")})

        # 6) revert
        if abs(num(s.get("revert"), -1) - num(p.get("revert"), -1)) > 1e-6:
            changed["revert"].append(
                {"id": rid, "model": model, "draw": p.get("draw"),
                 "src": s.get("revert"), "page": p.get("revert")})

        # 7) ignore_action
        if int(num(s.get("ignore_action"))) != int(num(p.get("ignore_action"))):
            changed["ignore_action"].append(
                {"id": rid, "model": model, "draw": p.get("draw"),
                 "src": s.get("ignore_action"), "page": p.get("ignore_action")})

    print()
    print("=== 归一化后的真实差异 ===")
    if not changed:
        print("  0")
    for f, items in sorted(changed.items(), key=lambda kv: -len(kv[1])):
        print("  %-16s %d" % (f, len(items)))

    if a.detail:
        for f, items in sorted(changed.items(), key=lambda kv: -len(kv[1])):
            print()
            print("--- %s（前 %d）---" % (f, min(a.limit, len(items))))
            for it in items[:a.limit]:
                print("  %-18s %-14s 真源=%-22r 页面=%r"
                      % (it["model"], it["draw"], it["src"], it["page"]))

    out = os.path.join(ROOT, ".diag", "audit_map_vs_source2.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"lost": lost, "gained": gained,
                   "changed": {k: v[:300] for k, v in changed.items()}},
                  f, ensure_ascii=False, indent=2)
    print()
    print("written:", out)


if __name__ == "__main__":
    main()
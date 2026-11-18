# -*- coding: utf-8 -*-
"""全量分类：真源有 parameter、页面为空的行，到底是什么。

这是「漏参数」最可疑的一类：真源说这行绑定某参数，页面却没绑。
若这行同时有 offset_x/offset_y（可拖动），那这条拖动在页面上**不会改任何参数**。

用法：py -3 scripts/diag/audit_param_missing.py
"""
import json
import os
import sys
from collections import Counter, defaultdict

ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.stdout.reconfigure(encoding="utf-8")

SRC = os.path.join(ROOT, "inputs", "azdata", "ship_l2d.json")
MAP = os.path.join(ROOT, "Output", "gallery_v2", "ship_l2d_map.json")


def main():
    src = json.load(open(SRC, encoding="utf-8"))
    mp = json.load(open(MAP, encoding="utf-8"))

    src_rows = [v for v in src.values() if isinstance(v, dict)]
    page_by_id = {}
    for model, rows in mp.items():
        for r in rows:
            if r.get("id"):
                page_by_id[r["id"]] = (model, r)

    all_diffs = []
    for r in src_rows:
        rid = r.get("id")
        if rid not in page_by_id:
            continue
        model, p = page_by_id[rid]
        s_par = str(r.get("parameter") or "").strip()
        p_par = str(p.get("param") or "").strip()
        if s_par == p_par:
            continue
        all_diffs.append({
            "id": rid, "model": model, "draw": p.get("draw") or r.get("draw_able_name"),
            "src_par": s_par, "page_par": p_par,
            "offset_x": r.get("offset_x"), "offset_y": r.get("offset_y"),
            "kind": p.get("kind"), "type": r.get("action_trigger") and "has_at" or "",
            "range": r.get("range"), "start": r.get("start_value"),
        })

    print("parameter 差异总数 : %d" % len(all_diffs))

    c = Counter()
    for it in all_diffs:
        s, p = it["src_par"], it["page_par"]
        if not p and s:
            c["页面空 / 真源有"] += 1
        elif not s and p:
            c["真源空 / 页面有"] += 1
        else:
            c["两边都有但不同"] += 1
    print()
    print("=== 分类 ===")
    for k, v in c.most_common():
        print("  %-20s %d" % (k, v))

    # 最可疑：页面空、真源有、且可拖动（有 offset）
    sus = [it for it in all_diffs
           if not it["page_par"] and it["src_par"]
           and (it["offset_x"] or it["offset_y"])]
    print()
    print("=== ★ 高危：真源绑了参数 + 可拖动，但页面 param 为空 ===")
    print("数量 : %d  ← 这些拖动在页面上不改任何参数" % len(sus))
    # 按页面模型统计
    mc = Counter(it["model"] for it in sus)
    print("涉及模型 : %d 个" % len(mc))
    print()
    print("--- 前 40 条 ---")
    for it in sus[:40]:
        print("  %-18s %-14s 真源=%-24s offx=%-6s offy=%-6s range=%s"
              % (it["model"], it["draw"], it["src_par"],
                 it["offset_x"], it["offset_y"], it["range"]))

    # 另一个可疑类：真源空、页面有
    sus2 = [it for it in all_diffs if not it["src_par"] and it["page_par"]]
    print()
    print("=== 反向：真源无参数、页面填了 ===")
    print("数量 : %d" % len(sus2))
    for it in sus2[:20]:
        print("  %-18s %-14s 真源=%s 页面=%s"
              % (it["model"], it["draw"], it["src_par"] or "(空)", it["page_par"]))

    out = os.path.join(ROOT, ".diag", "audit_param_missing.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"all": all_diffs, "high_risk": sus}, f, ensure_ascii=False, indent=2)
    print()
    print("written:", out)


if __name__ == "__main__":
    main()
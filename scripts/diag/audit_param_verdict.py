# -*- coding: utf-8 -*-
"""定性：300 条「moc3 有参数但页面 param 空」到底是哪一类。

管线 `build_ship_l2d_map.py:643-646` 有一条**故意**的规则：
    if kind == 'action' and extra.get('param_was_action'):
        param = None          # 判为 action 时，原参数名（其实是动作名）不能当 param 导出
注释说明理由：否则前端会照参数名去找 drawable（「点了没反应」的成因）。

⇒ 300 条里必然有一批是这条规则造成的**正确行为**，不能一律算缺陷。

分类：
    A. kind=action 且 param_was_action=True  → 管线故意置空（正确）
    B. kind=action 但 param_was_action=False → 需查：为什么置空
    C. kind≠action                          → **真缺陷**（该绑却没绑）
"""
import json
import os
import sys
from collections import Counter

ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.stdout.reconfigure(encoding="utf-8")

D = os.path.join(ROOT, ".diag", "audit_param_missing_moc3.json")


def main():
    d = json.load(open(D, encoding="utf-8"))
    real = d["real_defect"]
    print("待定性 : %d 条\n" % len(real))

    # 页面 row 里有 kind / param_was_action
    mp = json.load(open(os.path.join(ROOT, "Output", "gallery_v2", "ship_l2d_map.json"),
                        encoding="utf-8"))
    page = {}
    for model, rows in mp.items():
        for r in rows:
            if r.get("id"):
                page[r["id"]] = r

    buckets = {"A_action_paramwasaction": [], "B_action_notparamwas": [],
               "C_not_action": [], "D_no_page_row": []}
    for it in real:
        p = page.get(it["id"])
        if p is None:
            buckets["D_no_page_row"].append(it)
            continue
        kind = p.get("kind")
        pwa = bool(p.get("param_was_action"))
        if kind == "action" and pwa:
            buckets["A_action_paramwasaction"].append(it)
        elif kind == "action":
            buckets["B_action_notparamwas"].append(it)
        else:
            buckets["C_not_action"].append(it)

    print("=== 定性分类 ===")
    for k, v in buckets.items():
        print("  %-28s %d" % (k, len(v)))

    c = buckets["C_not_action"]
    print()
    print("=== ★ C 类（kind≠action，真缺陷）===")
    print("数量 : %d" % len(c))
    if c:
        mc = Counter(x["model"] for x in c)
        print("涉及模型 %d 个" % len(mc))
        print()
        drag = [x for x in c if x["offset_x"] or x["offset_y"]]
        print("其中可拖动（有 offset）: %d 条 ← 拖动不改任何参数" % len(drag))
        for x in drag[:40]:
            p = page.get(x["id"], {})
            print("  %-18s %-14s 参数=%-22s kind=%-8s offx=%-6s offy=%-6s range=%s"
                  % (x["model"], x["draw"], x["src_par"], p.get("kind"),
                     x["offset_x"], x["offset_y"], x["range"]))
        if not drag:
            print("  （无）")
            for x in c[:25]:
                p = page.get(x["id"], {})
                print("  %-18s %-14s 参数=%-22s kind=%s"
                      % (x["model"], x["draw"], x["src_par"], p.get("kind")))

    b = buckets["B_action_notparamwas"]
    print()
    print("=== B 类（kind=action 但 param_was_action=False）===")
    print("数量 : %d" % len(b))
    for x in b[:20]:
        p = page.get(x["id"], {})
        print("  %-18s %-14s 参数=%-22s action=%s"
              % (x["model"], x["draw"], x["src_par"], p.get("action")))

    out = os.path.join(ROOT, ".diag", "audit_param_verdict.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump({k: v for k, v in buckets.items()}, f, ensure_ascii=False, indent=2)
    print()
    print("written:", out)


if __name__ == "__main__":
    main()
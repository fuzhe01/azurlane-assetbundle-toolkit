# -*- coding: utf-8 -*-
"""l2d_t3_names.py — 查 T3 涉及参数的中文名与驱动件（只读）。"""
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
P = ["Param91", "Param97", "Param352", "Param494", "Param500", "Param502",
     "Param506", "Param163", "Param31", "Param144"]


def main():
    with open(os.path.join(ROOT, "Output", "gallery_v2", "l2d_runtime_meta.json"),
              encoding="utf-8") as f:
        meta = json.load(f)
    e = meta.get("ougen_8") or {}
    pn = e.get("params") or {}
    print("=" * 60)
    print("T3 相关参数的中文名")
    print("=" * 60)
    for p in P:
        nm = pn.get(p)
        print(f"  {p:<12} {nm if nm else '(无中文名)'}")

    # 从 ship_l2d 看是否有互动绑定
    with open(os.path.join(ROOT, "inputs", "azdata", "ship_l2d.json"), encoding="utf-8") as f:
        l2d = json.load(f)
    with open(os.path.join(ROOT, "inputs", "azdata", "ship_skin_template.json"), encoding="utf-8") as f:
        skin = json.load(f)

    def paint(sid):
        return (skin.get(str(sid)) or {}).get("painting") or ""

    print("\n" + "=" * 60)
    print("是否在 ship_l2d 里有互动绑定")
    print("=" * 60)
    found = {}
    for v in l2d.values():
        if not isinstance(v, dict):
            continue
        if paint(v.get("ship_skin_id")) != "ougen_8":
            continue
        prm = v.get("parameter")
        if prm in P:
            found.setdefault(prm, []).append({
                "draw": v.get("draw_able_name"),
                "range": v.get("range"),
                "at": str(v.get("action_trigger"))[:60],
            })
    for p in P:
        hits = found.get(p)
        if hits:
            print(f"  {p:<12} {hits}")
        else:
            print(f"  {p:<12} （无互动绑定）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
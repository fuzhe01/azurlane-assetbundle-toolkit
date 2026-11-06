# -*- coding: utf-8 -*-
"""diag_head_map.py — 查 TouchHead 在 ship_l2d_map 里有没有 action（只读）。"""
import json
import os
import sys
from collections import Counter

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
P = os.path.join(ROOT, "Output", "gallery_v2", "ship_l2d_map.json")


def main():
    with open(P, encoding="utf-8") as f:
        m = json.load(f)
    rows = m.get("ougen_8") or []
    print(f"ougen_8 共 {len(rows)} 条")
    print(f"kind 分布: {dict(Counter(r.get('kind') for r in rows))}")

    print("\n=== head/body/special 条目 ===")
    for r in rows:
        d = str(r.get("draw", "")).lower()
        if d in ("touchhead", "touchbody", "touchspecial"):
            print(f"  {json.dumps(r, ensure_ascii=False)[:240]}")

    print("\n=== 全部 action 条目 ===")
    for r in rows:
        if r.get("kind") == "action":
            print(f"  {str(r.get('draw')):<18} → {r.get('action')}")

    # 源包里 TouchHead 对应的 ship_l2d 行是什么
    print("\n=== ship_l2d.json 原始行（draw_able_name=TouchHead）===")
    AZ = os.path.join(ROOT, "inputs", "azdata")
    with open(os.path.join(AZ, "ship_l2d.json"), encoding="utf-8") as f:
        l2d = json.load(f)
    with open(os.path.join(AZ, "ship_skin_template.json"), encoding="utf-8") as f:
        skin = json.load(f)

    def paint(sid):
        return (skin.get(str(sid)) or {}).get("painting") or ""

    for k, v in l2d.items():
        if not isinstance(v, dict):
            continue
        if paint(v.get("ship_skin_id")) != "ougen_8":
            continue
        d = str(v.get("draw_able_name") or "")
        if d.lower() in ("touchhead", "touchbody", "touchspecial"):
            at = v.get("action_trigger")
            print(f"  {k}: draw={d}  parameter={v.get('parameter')!r}  "
                  f"action_trigger={json.dumps(at, ensure_ascii=False)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
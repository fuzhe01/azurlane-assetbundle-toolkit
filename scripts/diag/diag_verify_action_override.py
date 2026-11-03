# -*- coding: utf-8 -*-
"""diag_verify_action_override.py — 验证「parameter 实为动作名」的修正（只读）。"""
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
G = os.path.join(ROOT, "Output", "gallery_v2")


def main():
    with open(os.path.join(G, "ship_l2d_map.json"), encoding="utf-8") as f:
        m = json.load(f)
    with open(os.path.join(ROOT, ".diag", "hitareas_truth.json"), encoding="utf-8") as f:
        truth = json.load(f)

    print("=" * 90)
    print("修正效果：qiershazhi_2 与 ougen_8 的 kind 分布")
    print("=" * 90)
    for model in ("qiershazhi_2", "ougen_8", "yilishabai_6"):
        rows = m.get(model) or []
        from collections import Counter
        c = Counter(r.get("kind") for r in rows)
        print(f"\n  {model}: {len(rows)} 条  {dict(c)}")

        # 列出 override 过的条目
        ov = [r for r in rows if r.get("param_was_action")]
        if ov:
            print(f"  ✅ 新增 action（原 parameter 是动作名）: {len(ov)}")
            for r in ov[:18]:
                print(f"      {r.get('draw'):<16} action={r.get('action'):<18}"
                      f"  param={r.get('param')}")

        # 仍然缺动作组的区
        t = truth.get(model) or {}
        areas = t.get("areas") or []
        groups = t.get("groups") or {}
        nulls = [a for a in areas if not groups.get(a)]
        # 用 ship_l2d_map 看这些 draw 是否有 action
        draw_by_action = {}
        for r in rows:
            if r.get("kind") == "action" and r.get("draw"):
                draw_by_action[r["draw"].lower()] = r.get("action")
        still = [a for a in nulls if a.lower() not in draw_by_action]
        print(f"  真源缺动作组 {len(nulls)} 个 → 修正后仍缺 {len(still)} 个: {still[:12]}")

    print("\n" + "=" * 90)
    print("判定")
    print("=" * 90)
    total_ov = sum(1 for model in m for r in (m.get(model) or [])
                   if r.get("param_was_action"))
    print(f"  全库 override 生效条目: {total_ov}")
    if total_ov:
        print("  ✅ 「parameter 实为动作名」已被识别并改为 action 语义")
        print("     ⇒ 这些区现在会播动作，而不是去找同名参数（旧行为 ⇒ 点了没反应）")
    else:
        print("  ⚠️ 没有生效条目 ⇒ 判据可能没命中")
    return 0


if __name__ == "__main__":
    sys.exit(main())
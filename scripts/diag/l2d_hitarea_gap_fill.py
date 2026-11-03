# -*- coding: utf-8 -*-
"""l2d_hitarea_gap_fill.py — 查「区没有动作组」能否从真源补上（只读）。

现状（.diag/hitareas_truth.json，本仓库）：
  ougen_8       44 区，其中 groups=None 的 **13 个**
  qiershazhi_2  26 区，其中 **19 个**
  yilishabai_6   3 区，其中 **3 个**（全部）

groups[区名] = 该区点击后播的动作组。None ⇒ 点了没反应。

本脚本查三处真源能不能补：
  ① `ship_l2d.json` 的 `action_trigger.action`（按 draw_able_name 匹配）
  ② `ship_l2d.json` 的 `action_trigger.parameter`（参数型，不播动作但有别的反应）
  ③ 区名 → 动作组的命名规则（TouchIdleN→touch_idleN，TouchDragN→?）
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
AZ = os.path.join(ROOT, "inputs", "azdata")
TRUTH = os.path.join(ROOT, ".diag", "hitareas_truth.json")


def main():
    with open(TRUTH, encoding="utf-8") as f:
        truth = json.load(f)
    with open(os.path.join(AZ, "ship_l2d.json"), encoding="utf-8") as f:
        l2d = json.load(f)
    with open(os.path.join(AZ, "ship_skin_template.json"), encoding="utf-8") as f:
        skin = json.load(f)

    def paint(sid):
        return (skin.get(str(sid)) or {}).get("painting") or ""

    # 按模型建 draw_able_name → 条目 索引
    by_model_draw = {}
    for k, v in l2d.items():
        if not isinstance(v, dict):
            continue
        m = paint(v.get("ship_skin_id"))
        if not m:
            continue
        draw = (v.get("draw_able_name") or "").strip()
        if not draw:
            continue
        by_model_draw.setdefault(m, {})[draw.lower()] = v

    for model in ("ougen_8", "qiershazhi_2", "yilishabai_6"):
        t = truth.get(model) or {}
        areas = t.get("areas") or []
        groups = t.get("groups") or {}
        nulls = [a for a in areas if not groups.get(a)]
        print("=" * 92)
        print(f"{model}: {len(areas)} 区，缺动作组 {len(nulls)} 个")
        print("=" * 92)
        if not nulls:
            print("  ✅ 全部有动作组")
            continue

        dmap = by_model_draw.get(model, {})
        fillable = []
        params = []
        unknown = []
        for a in nulls:
            ent = dmap.get(a.lower())
            if not ent:
                unknown.append(a)
                continue
            at = ent.get("action_trigger") or {}
            act = None
            if isinstance(at, dict):
                act = at.get("action")
            if act:
                fillable.append((a, act, "action_trigger.action"))
                continue
            prm = ent.get("parameter")
            if prm:
                params.append((a, prm))
                continue
            unknown.append(a)

        print(f"\n  ✅ 能从 `action_trigger.action` 补的: {len(fillable)}")
        for a, act, src in fillable[:15]:
            print(f"      {a:<18} → {act}   （{src}）")

        print(f"\n  ⚠️ 是「参数型」区（点了改参数，不播动作）: {len(params)}")
        for a, prm in params[:15]:
            print(f"      {a:<18} → parameter={prm}")

        print(f"\n  ❓ 真源里找不到对应条目: {len(unknown)}")
        for a in unknown[:15]:
            print(f"      {a}")

        # 命名规则兜底
        import re
        rule = []
        for a in unknown:
            m = re.match(r"Touch(Idle|Drag)(\d+)$", a, re.I)
            if m:
                kind, n = m.group(1).lower(), m.group(2)
                rule.append((a, f"touch_{kind}{n}"))
        if rule:
            print(f"\n  🔧 可**按命名规则**兜底: {len(rule)}")
            for a, g in rule[:15]:
                print(f"      {a:<18} → {g}（规则推断，需验证存在性）")

    # 汇总
    print("\n" + "=" * 92)
    print("判定")
    print("=" * 92)
    for model in ("ougen_8", "qiershazhi_2", "yilishabai_6"):
        t = truth.get(model) or {}
        areas = t.get("areas") or []
        groups = t.get("groups") or {}
        nulls = [a for a in areas if not groups.get(a)]
        dmap = by_model_draw.get(model, {})
        can = sum(1 for a in nulls
                  if (dmap.get(a.lower()) or {}).get("action_trigger", {}) and
                  isinstance((dmap.get(a.lower()) or {}).get("action_trigger"), dict) and
                  ((dmap.get(a.lower()) or {}).get("action_trigger") or {}).get("action"))
        prm = sum(1 for a in nulls
                  if not ((dmap.get(a.lower()) or {}).get("action_trigger") or {}).get("action")
                  and (dmap.get(a.lower()) or {}).get("parameter"))
        print(f"  {model:<18} 缺 {len(nulls):>2} 个 → "
              f"可补动作 {can:>2} / 参数型 {prm:>2} / 其它 {len(nulls)-can-prm:>2}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
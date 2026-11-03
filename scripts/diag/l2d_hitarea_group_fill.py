# -*- coding: utf-8 -*-
"""l2d_hitarea_group_fill.py — 用「区名 → 动作组」真源规则补 groups=None（只读）。

现状：
  ougen_8       44 区，13 个 groups=None → 全是**参数型区**（真源明确 ignore_action=1）✅ 正常
  qiershazhi_2  26 区，19 个 groups=None → 其中 3 个是 TouchHead/Body/Special，
                模型**确实有** touch_head/touch_body/touch_special 动作 ⇒ **应该补上**
  yilishabai_6   3 区，3 个 groups=None → 同样有 touch_head/body/special ⇒ **应该补上**

判据（严格，三条都要满足才补）：
  ① 区名 `TouchXxx` 规范化后与某条**真实存在**的动作组同名（大小写/下划线不敏感）；
  ② **该区在 `ship_l2d` 里不是参数型**（没有 `parameter`，或 `parameter` 是 `empty`）。
     这一条是关键：`ougen_8` 的 `TouchDrag1/2/3` 按名字能匹配到 `touch_drag1/2/3`，
     但它们在真源里是**参数型**（`parameter=BondEyes/BondMouth/ChestMoney`），
     `groups=None` 是**正确语义**（点了改参数、不播动作）。若按名字硬补，
     会把「点一下切束缚眼罩」的行为改成「播 touch_drag1 动作」⇒ 破坏真源行为。
  ③ 该动作组在 truth 里没有被别的区占用过（避免两个区抢同一个动作）

为什么要它：`qiershazhi_2` / `yilishabai_6` 的 `TouchHead/Body/Special` 没有动作组
（真源 `groups=None` 且它们**也不是参数型**），而模型其实有
`touch_head/body/special.motion3.json` ⇒ 点了没反应，这是**真缺口**。
"""
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TRUTH = os.path.join(ROOT, ".diag", "hitareas_truth.json")
LIVE2D = os.path.join(ROOT, "Output", "Live2D")


def load_param_areas():
    """{模型: {draw_able_name 小写: parameter}} —— 真源里「该区驱动参数」的证据。

    有 parameter 且不是 'empty' ⇒ 该区是**参数型**，`groups=None` 是正确语义，
    不得按名字硬补动作组（会破坏「点一下切参数」的真源行为）。
    """
    import os as _os
    AZ = _os.path.join(ROOT, "inputs", "azdata")
    try:
        with open(_os.path.join(AZ, "ship_l2d.json"), encoding="utf-8") as f:
            l2d = json.load(f)
        with open(_os.path.join(AZ, "ship_skin_template.json"), encoding="utf-8") as f:
            skin = json.load(f)
    except Exception:
        return {}

    def paint(sid):
        return (skin.get(str(sid)) or {}).get("painting") or ""

    out = {}
    for row in l2d.values():
        if not isinstance(row, dict):
            continue
        m = paint(row.get("ship_skin_id"))
        if not m:
            continue
        draw = (row.get("draw_able_name") or "").strip().lower()
        prm = row.get("parameter")
        if draw and prm and prm != "empty":
            out.setdefault(m, {})[draw] = prm
    return out


def norm(s):
    """区名/动作名的规范化：小写、去下划线、去 'touch' 前缀。"""
    s = str(s).lower().replace("_", "").replace("-", "")
    if s.startswith("touch"):
        s = s[5:]
    return s


def groups_of(model):
    d = os.path.join(LIVE2D, model, "motion")
    if not os.path.isdir(d):
        return []
    return [f[:-len(".motion3.json")] for f in os.listdir(d)
            if f.endswith(".motion3.json")]


def main():
    with open(TRUTH, encoding="utf-8") as f:
        truth = json.load(f)

    print("=" * 94)
    print("用「区名 ↔ 真实动作组」规范化匹配补 groups=None")
    print("=" * 94)

    total_fill = 0
    plan = {}
    param_areas = load_param_areas()
    skipped_param = 0
    for model, t in sorted(truth.items()):
        areas = t.get("areas") or []
        groups = dict(t.get("groups") or {})
        nulls = [a for a in areas if not groups.get(a)]
        if not nulls:
            continue
        grp = groups_of(model)
        if not grp:
            continue
        # 已被占用的动作组（真源已配好的），避免两个区抢同一个动作
        used = {v for v in groups.values() if v}
        idx = {}
        for g in grp:
            idx.setdefault(norm(g), []).append(g)
        pa = param_areas.get(model, {})

        filled = {}
        for a in nulls:
            # ② ��数型区绝不能补（真源 groups=None 是对的）
            if a.lower() in pa:
                skipped_param += 1
                continue
            k = norm(a)
            cand = idx.get(k)
            if not cand or len(cand) != 1:
                continue
            g = cand[0]
            if g in used:          # ③ 已被别的区占用
                continue
            filled[a] = g
        if filled:
            plan[model] = (nulls, filled, len(grp))
            total_fill += len(filled)

    # 输出前 12 个模型
    shown = 0
    for model, (nulls, filled, ng) in plan.items():
        if shown >= 12:
            break
        shown += 1
        print(f"\n  {model}  (动作组 {ng} 个，缺 {len(nulls)} → 可补 {len(filled)})")
        for a, g in list(filled.items())[:10]:
            print(f"      {a:<16} → {g}")

    print(f"\n  合计可补 {total_fill} 个区，涉及 {len(plan)} 个模型")

    # 不能补的（真·无动作）
    print("\n" + "=" * 94)
    print("无法补的（保持 None，需人工确认）")
    print("=" * 94)
    n_unfill = 0
    for model, t in sorted(truth.items()):
        areas = t.get("areas") or []
        groups = t.get("groups") or {}
        nulls = [a for a in areas if not groups.get(a)]
        if not nulls:
            continue
        filled = (plan.get(model) or (None, {}, 0))[1]
        rest = [a for a in nulls if a not in filled]
        if not rest:
            continue
        n_unfill += len(rest)
        if n_unfill <= 60:
            print(f"  {model:<22} {rest}")
    print(f"\n  合计 {n_unfill} 个（这些是真源里没有对应动作组的区，多为参数型）")

    # 写回（--apply）
    if "--apply" in sys.argv:
        if not plan:
            print("\n  （无可补项，未写盘）")
            return 0
        backup = TRUTH.replace(".json", ".bak.json")
        with open(TRUTH, encoding="utf-8") as f:
            orig = f.read()
        if not os.path.isfile(backup):
            with open(backup, "w", encoding="utf-8") as f:
                f.write(orig)
            print(f"\n  已备份原文件 → {backup}")
        for model, (_nulls, filled, _ng) in plan.items():
            g = truth[model].setdefault("groups", {})
            g.update(filled)
            # 标记来源，便于审计
            truth[model].setdefault("groups_source", {})
            for a in filled:
                truth[model]["groups_source"][a] = "name-match"
        with open(TRUTH, "w", encoding="utf-8") as f:
            json.dump(truth, f, ensure_ascii=False, indent=1)
        print(f"\n  ✅ 已写回 {TRUTH}（补 {total_fill} 个区）")

    return 0


if __name__ == "__main__":
    sys.exit(main())
# -*- coding: utf-8 -*-
"""l2d_reactpos_truth_hunt.py — 找 react_pos 的游戏真源证据（只读）。

用户要求：「找出游戏真源证据，证明 react_pos 的作用和是否必要」。

已知（§189 已判定的部分）：
  · react_pos 值 = 点击后参数要移动到的目标值
  · 103 行有数据，77 行落在 range 内，val/span 中位 0.4、众数 0.5
  · 与 look.Factor 不等（8等/23不等）⇒ 不是跟随增益
  · 与 offset 同现 0/103 ⇒ 不是拖动灵敏度

本轮要查的**新角度**（找游戏代码层面的证据）：
  T1 `react_pos` 与 `action_trigger` 的关系：
     同一个区既有 react_pos 又有 action 时，两者是什么关系？
     （若 react_pos 只在「没有 action」的区出现，说明它是 action 的替代品）
  T2 `react_pos` 与 `type` 的关系：
     是否只在特定 type（如 DRAG_CLICK_ACTION=2）下出现？
  T3 与 `react_condition` / `ignore_react` 的共现率
  T4 全库分布：多少行、涉及多少模型、每模型多少条
"""
import json
import os
import sys
from collections import Counter, defaultdict

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
AZ = os.path.join(ROOT, "inputs", "azdata")


def main():
    with open(os.path.join(AZ, "ship_l2d.json"), encoding="utf-8") as f:
        l2d = json.load(f)
    with open(os.path.join(AZ, "ship_skin_template.json"), encoding="utf-8") as f:
        skin = json.load(f)

    def paint(sid):
        return (skin.get(str(sid)) or {}).get("painting") or ""

    rows = []
    for k, v in l2d.items():
        if not isinstance(v, dict):
            continue
        rx, ry = v.get("react_pos_x"), v.get("react_pos_y")
        has = (str(rx) not in ("0", "", "None")) or (str(ry) not in ("0", "", "None"))
        if not has:
            continue
        at = None
        if v.get("action_trigger"):
            try:
                at = json.loads(v["action_trigger"]) if isinstance(v["action_trigger"], str) else v["action_trigger"]
            except Exception:
                at = None
        rows.append({
            "model": paint(v.get("ship_skin_id")),
            "param": v.get("parameter"),
            "draw": v.get("draw_able_name"),
            "rx": rx, "ry": ry,
            "at": at,
            "type": (at or {}).get("type") if isinstance(at, dict) else None,
            "action": (at or {}).get("action") if isinstance(at, dict) else None,
            "circle": (at or {}).get("circle") if isinstance(at, dict) else None,
            "react": v.get("react_condition"),
            "ignore_react": v.get("ignore_react"),
            "range": v.get("range"),
        })

    print("=" * 84)
    print(f"react_pos 全库分布：{len(rows)} 行")
    print("=" * 84)
    models = Counter(r["model"] for r in rows)
    print(f"  涉及模型 {len(models)} 个：")
    for m, n in models.most_common(12):
        print(f"    {m:<20}{n} 条")

    # ===== T1：有 action 的比例 =====
    print("\n" + "=" * 84)
    print("T1：react_pos 与 action_trigger.action 的关系")
    print("=" * 84)
    with_act = sum(1 for r in rows if r["action"])
    with_at = sum(1 for r in rows if r["at"])
    with_circle = sum(1 for r in rows if r["circle"])
    no_at = len(rows) - with_at
    print(f"  有 action_trigger 的: {with_at} / {len(rows)}")
    print(f"    其中带 action 的  : {with_act}")
    print(f"    其中 circle 型    : {with_circle}")
    print(f"  完全没有 action_trigger 的: {no_at}")
    if no_at == len(rows):
        print("  ⇒ react_pos 只出现在**没有动作**的行上 ⇒ 它是 action 的替代品（参数型反应）")
    elif no_at == 0:
        print("  ⇒ react_pos 与 action 共存 ⇒ 它是动作**之外**的额外反应")
    else:
        print(f"  ⇒ 混合：{no_at} 行无 action，{with_at} 行有")

    # ===== T2：type 分布 =====
    print("\n" + "=" * 84)
    print("T2：react_pos 出现在哪些 action_trigger.type 上")
    print("=" * 84)
    tc = Counter(r["type"] for r in rows)
    for t, n in sorted(tc.items(), key=lambda x: -x[1]):
        print(f"  type={t}: {n} 行")

    # ===== T3：与 react_condition / ignore_react 共现 =====
    print("\n" + "=" * 84)
    print("T3：与 react_condition / ignore_react 共现")
    print("=" * 84)
    with_rc = sum(1 for r in rows if r["react"])
    with_ir = sum(1 for r in rows if str(r["ignore_react"]) == "0")
    print(f"  带 react_condition: {with_rc} / {len(rows)}")
    print(f"  ignore_react=0（允许反应）: {with_ir} / {len(rows)}")

    # ===== T4：react_pos 值 vs range 的关系（复核）=====
    print("\n" + "=" * 84)
    print("T4：react_pos 值 vs range（复核 §189 的结论）")
    print("=" * 84)
    exact_end = 0
    half = 0
    other = 0
    samples = []
    for r in rows:
        rg = r["range"]
        if not (isinstance(rg, list) and len(rg) == 2):
            continue
        lo, hi = rg
        span = hi - lo
        if span <= 0:
            continue
        for val in (r["rx"], r["ry"]):
            try:
                fv = float(val)
            except (TypeError, ValueError):
                continue
            if fv == 0:
                continue
            if abs(abs(fv - lo) - 0) < 1e-9 or abs(fv - hi) < 1e-9:
                exact_end += 1
            elif abs(abs(fv - lo) / span - 0.5) < 0.05:
                half += 1
            else:
                other += 1
                if len(samples) < 6:
                    samples.append((r["model"], r["param"], fv, rg))
    print(f"  等于 range 端点: {exact_end}")
    print(f"  约等于 range 中点(50%): {half}")
    print(f"  其它: {other}")
    for s in samples:
        print(f"    其它样例: {s[0]:<16}{str(s[1]):<18}{s[2]}  range={s[3]}")

    # ===== 结论 =====
    print("\n" + "=" * 84)
    print("结论（供决策）")
    print("=" * 84)
    if no_at > 0 and with_act == 0:
        print("  ★ react_pos 全部出现在「没有 action」的行上")
        print("    ⇒ 语义 = 「这个区不播动作，只让参数动一下」")
        print("    ⇒ 对**有 action 的区**，react_pos 是多余的（动作本身就有反应）")
        print("    ⇒ 建议：只在 `没有 action` 时启用 react_pos")
    elif with_act > 0:
        print(f"  ★ {with_act} 行同时有 action 和 react_pos")
        print("    ⇒ 说明游戏里「播动作」与「参数位移」是两件事，可能同时发生")
    print(f"\n  react_pos 涉及 {len(models)} 个模型 / {len(rows)} 行 —— 占比很小")
    return 0


if __name__ == "__main__":
    sys.exit(main())

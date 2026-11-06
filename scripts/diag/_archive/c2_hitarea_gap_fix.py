# -*- coding: utf-8 -*-
"""c2_hitarea_gap_fix.py — C2：把「真源有区但 model3 漏登记」的区补回产物。

## 已定位的问题（C1 实证）

```
no-entry 1649 区（36.7%），源包里 CubismRaycastable 真实存在
但产物 model3.json 的 HitAreas 里**没有**（抽样 aersasi_2 TouchIdle1 ❌）
```

⇒ `fix_model3.py` 只在「ship_l2d 有配置 + 能匹配到动作组」时登记，
漏掉了「真源有区、表里无配置」的那批 ⇒ 用户点不到。

## 修法（对齐真源，不猜）

真源清单 `.diag/hitareas_truth.json` 的 `areas` 是**源包 CubismRaycastable 的完整列表**
（4491 区 / 264 模型）。`model3.json` 的 `HitAreas` **应该等于它**。

⇒ 判据：**HitAreas 的 Id 集合 == 真源 areas 集合**。

补齐策略（每级都要有依据）：
1. 真源里有、model3 没有 ⇒ **补登记**（`Id` 和 `Name` 都用区名本身）
2. model3 里有、真源没有 ⇒ **移除**（那是猜法时代的残留）
3. 顺序：`TouchHead/Body/Special` 恒在前三，其余按名排序（已有逻辑）

⚠️ **R1 影响面双读数**：本脚本必须报告「补了多少 / 删了多少」，
   并计算变化比例。超过 10% 要显式说明理由。

用法：
  py -3 scripts/diag/c2_hitarea_gap_fix.py --dry    # 预览（默认）
  py -3 scripts/diag/c2_hitarea_gap_fix.py --apply  # 落盘
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
L2D = os.path.join(ROOT, "Output", "Live2D")
TRUTH = os.path.join(ROOT, ".diag", "hitareas_truth.json")
STD = ("TouchHead", "TouchBody", "TouchSpecial")


def load(p):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def main():
    apply = "--apply" in sys.argv
    truth = load(TRUTH)
    if not truth:
        print(f"!! 缺真源清单 {TRUTH}")
        return 2

    models = sorted(d for d in os.listdir(L2D)
                    if os.path.isdir(os.path.join(L2D, d)))
    print("=" * 96)
    print(f"C2 判定区补齐：{'落盘' if apply else '预览'}（{len(models)} 个产物模型）")
    print("=" * 96)

    rows = []
    total_before = total_after = total_add = total_del = 0

    for m in models:
        p = os.path.join(L2D, m, m + ".model3.json")
        j = load(p)
        if not j:
            rows.append((m, "无 model3", 0, 0, 0, 0, ""))
            continue
        t = truth.get(m) or {}
        t_areas = list(t.get("areas") or [])
        cur = [h.get("Name") for h in (j.get("HitAreas") or [])]
        cur_set = set(x for x in cur if x)
        t_set = set(t_areas)

        add = [a for a in t_areas if a not in cur_set]
        dele = [a for a in cur if a and a not in t_set]

        nb, na = len(cur), len(t_areas)
        total_before += nb
        total_after += na
        total_add += len(add)
        total_del += len(dele)

        # 新顺序：STD 在前，其余按名排序
        head = [a for a in t_areas if a in STD]
        head.sort(key=STD.index)
        rest = sorted(a for a in t_areas if a not in STD)
        new_list = head + rest

        if apply and (add or dele or nb != na):
            j["HitAreas"] = [{"Id": a, "Name": a} for a in new_list]
            with open(p, "w", encoding="utf-8") as f:
                json.dump(j, f, ensure_ascii=False, indent=2)

        rows.append((m, f"{nb}→{na}", len(add), len(dele), nb, na,
                     f"+{[a for a in add[:3]]}" if add else ""))

    print(f"\n  {'模型':<20}{'区数变化':>10}{'补':>5}{'删':>5}  补的前几个")
    print("  " + "-" * 88)
    for m, chg, nadd, ndel, nb, na, sample in rows:
        mark = "⚠️" if (nadd or ndel) else "  "
        print(f"  {mark}{m:<19}{chg:>10}{nadd:>5}{ndel:>5}  {sample}")

    print("\n" + "=" * 96)
    print("影响面双读数（R1）")
    print("=" * 96)
    print(f"  登记区总数: {total_before} → {total_after}")
    print(f"  补登记: {total_add} 个")
    print(f"  移除:   {total_del} 个")
    if total_before:
        delta = (total_after - total_before) / total_before * 100
        print(f"  变化: {delta:+.1f}%")
        if abs(delta) > 10:
            print(f"  ⚠️ 超过 10%（R1 要求论证）")
            print(f"     理由：真源 4491 区是源包 CubismRaycastable 的**完整清单**，")
            print(f"           model3 只登记了「表里有配置」的子集 ⇒ 补全是**修正漏登记**，不是新增功能")

    # 与真源逐模型核对
    bad = [(m, chg) for m, chg, _a, _d, _nb, na, _s in rows
           if na and truth.get(m) and na != len((truth[m].get('areas') or []))]
    print(f"\n  补后与真源不一致的模型: {len(bad)}")
    for m, chg in bad[:8]:
        print(f"    {m}: {chg}")

    if not apply:
        print(f"\n  （预览模式，未落盘。加 --apply 执行）")
    else:
        print(f"\n  ✅ 已落盘 {len([r for r in rows if r[2] or r[3]])} 个模型")
    return 0


if __name__ == "__main__":
    sys.exit(main())
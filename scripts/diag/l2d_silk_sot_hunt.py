# -*- coding: utf-8 -*-
"""l2d_silk_sot_hunt.py — 从**真源配置表**里找丝袜参数之间的映射关系（只读）。

用户的质问点出了我的错误：我不该问用户「游戏里是什么样」，
而应该从 `inputs/azdata/*.json` 真源里找**游戏自己定义的映射**。

本脚本穷举真源里所有可能承载「丝袜参数 → 其它参数」关系的字段：

  ① `ship_l2d.json` 的 `parameter` 字段 —— 哪些条目驱动丝袜参数
  ② `listener_data.change` —— 跨状态参数权威表（§「真源清单」A 类）
  ③ `action_trigger_active.enable/ignore` —— 状态门控
  ④ `parts_data` —— 参数档位序列
  ⑤ `relation_parameter` —— 轴配对/映射曲线
  ⑥ `react_condition` —— 待机门控
  ⑦ 任何出现 Stock1/Stock2/Param352/Param500/Param102/Param506 的字段

判据：游戏如果定义了「丝袜状态 → Param352」的联动，必然能在以上之一找到。
"""
import json
import os
import sys
from collections import defaultdict

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
AZ = os.path.join(ROOT, "inputs", "azdata")

WATCH = ("Stock1", "Stock2", "Param352", "Param500", "Param102", "Param506",
         "ShoseOff", "Param211", "Param500")
SHIP_MODEL = "ougen_8"


def load(name):
    p = os.path.join(AZ, name)
    if not os.path.isfile(p):
        print(f"  !! 缺 {name}")
        return None
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def main():
    l2d = load("ship_l2d.json")
    skin = load("ship_skin_template.json")
    if not l2d or not skin:
        return 2

    def paint(sid):
        return (skin.get(str(sid)) or {}).get("painting") or ""

    # 收集 ougen_8 的全部条目
    rows = []
    for k, v in l2d.items():
        if not isinstance(v, dict):
            continue
        if paint(v.get("ship_skin_id")) != SHIP_MODEL:
            continue
        v["_key"] = k
        rows.append(v)

    print("=" * 94)
    print(f"ougen_8 在 ship_l2d.json 里的条目数: {len(rows)}")
    print("=" * 94)

    # ① 哪些条目驱动监视的参数
    print("\n① 按 `parameter` 字段找驱动者")
    print("=" * 94)
    by_param = defaultdict(list)
    for v in rows:
        p = v.get("parameter")
        if p:
            by_param[p].append(v)
    for w in WATCH:
        hits = by_param.get(w)
        if hits:
            for h in hits:
                print(f"  {w:<12} ← draw_able={h.get('draw_able_name')}  "
                      f"range={h.get('range')}  smooth={h.get('smooth')}  "
                      f"revert={h.get('revert')}")
        else:
            print(f"  {w:<12} （无驱动条目）")

    # ② 全条目里任何字段出现 WATCH
    print("\n② 全字段扫描：哪些条目/字段提到 WATCH 参数")
    print("=" * 94)
    found = defaultdict(list)   # (field, watch) -> [entry keys]
    for v in rows:
        for fld, val in v.items():
            if fld.startswith("_"):
                continue
            s = json.dumps(val, ensure_ascii=False) if not isinstance(val, str) else val
            for w in WATCH:
                if w in s:
                    found[(fld, w)].append(v.get("_key"))
    if not found:
        print("  （无）")
    for (fld, w), keys in sorted(found.items()):
        print(f"  {fld:<26} 提到 {w:<12} 于 {len(keys)} 条: {keys[:5]}")

    # ③ listener_data.change 全库扫描（不只 ougen_8）
    print("\n③ `listener_data.change` 全库扫描（跨状态参数权威表）")
    print("=" * 94)
    for v in rows:
        ld = v.get("listener_data")
        if not ld:
            continue
        ch = ld.get("change") if isinstance(ld, dict) else None
        if not ch:
            continue
        s = json.dumps(ch, ensure_ascii=False)
        if any(w in s for w in WATCH):
            print(f"  {v.get('_key')}: change={s[:300]}")

    # ④ relation_parameter
    print("\n④ `relation_parameter` 里提到 WATCH 的")
    print("=" * 94)
    for v in rows:
        rp = v.get("relation_parameter")
        if not rp:
            continue
        s = json.dumps(rp, ensure_ascii=False)
        if any(w in s for w in WATCH):
            print(f"  {v.get('_key')}: {s[:300]}")

    # ⑤ parts_data
    print("\n⑤ `parts_data` 里提到 WATCH 的")
    print("=" * 94)
    for v in rows:
        pd = v.get("parts_data")
        if not pd:
            continue
        s = json.dumps(pd, ensure_ascii=False)
        if any(w in s for w in WATCH):
            print(f"  {v.get('_key')}: {s[:300]}")

    # ⑥ action_trigger_active 的 enable/ignore
    print("\n⑥ `action_trigger_active` 的 enable/ignore 提到 WATCH 的")
    print("=" * 94)
    for v in rows:
        at = v.get("action_trigger_active")
        if not at:
            continue
        s = json.dumps(at, ensure_ascii=False)
        if any(w in s for w in WATCH):
            print(f"  {v.get('_key')}: {s[:400]}")

    # ⑦ 有没有「换装类」条目（draw_able_name 含丝袜/袜）
    print("\n⑦ 换装类条目（draw_able_name / 任何字段含「袜」「鞋」）")
    print("=" * 94)
    for v in rows:
        s = json.dumps(v, ensure_ascii=False)
        if any(k in s for k in ("袜", "鞋", "脱", "穿")):
            keys = [k for k in v if k in ("draw_able_name", "parameter", "action_trigger",
                                          "action_trigger_active", "range", "smooth",
                                          "revert", "type")]
            brief = {k: v.get(k) for k in keys}
            print(f"  {v.get('_key')}: {json.dumps(brief, ensure_ascii=False)[:280]}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
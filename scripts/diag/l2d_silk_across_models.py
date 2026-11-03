# -*- coding: utf-8 -*-
"""l2d_silk_across_models.py — 跨模型找「丝袜实现」的多种范式（只读）。

用户的质问正确：应该从真源找，不该问用户。
但既然 `ougen_8` 的 3 个丝袜区都没有联动配置，说明**联动可能在别处**。

本脚本跨全库扫：
  ① 哪些模型的 `parameter` 字段驱动含「袜」名字的参数
  ② 哪些模型的 `listener_data.change` 提到袜子参数
  ③ 哪些模型的 `relation_parameter` 提到袜子参数
  ④ 哪些模型的 `parts_data` 提到袜子参数
  ⑤ `save_parameter=1` 的条目有哪些（表示「参数会被存档」）
  ⇒ 从这些范式差异反推「正确的丝袜实现应该长什么样」
"""
import json
import os
import sys
from collections import defaultdict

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

    # 按模型聚合
    by_model = defaultdict(list)
    for k, v in l2d.items():
        if not isinstance(v, dict):
            continue
        m = paint(v.get("ship_skin_id"))
        if m:
            v["_key"] = k
            by_model[m].append(v)

    print(f"全库模型数: {len(by_model)}")

    # ① 哪些模型有「袜」类驱动参数
    print("\n" + "=" * 90)
    print("① 哪些模型有「袜」类**玩家可点驱动**参数")
    print("=" * 90)
    for model, rows in sorted(by_model.items()):
        hits = []
        for v in rows:
            p = v.get("parameter") or ""
            if any(k in p for k in ("Stock", "Sock", "Silk", "袜")):
                hits.append((p, v.get("draw_able_name"), v.get("range")))
        if hits:
            print(f"  {model:<18} {hits}")

    # ② listener_data.change 提到袜子参数的模型
    print("\n" + "=" * 90)
    print("② `listener_data.change` 提到袜子参数（跨状态参数权威表）")
    print("=" * 90)
    any_hit = False
    for model, rows in sorted(by_model.items()):
        for v in rows:
            ld = v.get("listener_data")
            if not ld:
                continue
            s = json.dumps(ld, ensure_ascii=False)
            if any(k in s for k in ("Stock", "Sock", "Silk", "袜")):
                print(f"  {model:<18} {v.get('_key')}: {s[:300]}")
                any_hit = True
    if not any_hit:
        print("  （全库无）")

    # ③ relation_parameter
    print("\n" + "=" * 90)
    print("③ `relation_parameter` 提到袜子参数")
    print("=" * 90)
    any_hit = False
    for model, rows in sorted(by_model.items()):
        for v in rows:
            rp = v.get("relation_parameter")
            if not rp:
                continue
            s = json.dumps(rp, ensure_ascii=False)
            if any(k in s for k in ("Stock", "Sock", "Silk", "袜")):
                print(f"  {model:<18} {v.get('_key')}: {s[:300]}")
                any_hit = True
    if not any_hit:
        print("  （全库无）")

    # ④ parts_data
    print("\n" + "=" * 90)
    print("④ `parts_data` 提到袜子参数")
    print("=" * 90)
    any_hit = False
    for model, rows in sorted(by_model.items()):
        for v in rows:
            pd = v.get("parts_data")
            if not pd:
                continue
            s = json.dumps(pd, ensure_ascii=False)
            if any(k in s for k in ("Stock", "Sock", "Silk", "袜")):
                print(f"  {model:<18} {v.get('_key')}: {s[:300]}")
                any_hit = True
    if not any_hit:
        print("  （全库无）")

    # ⑤ save_parameter=1 的条目统计
    print("\n" + "=" * 90)
    print("⑤ `save_parameter=1` 的条目（参数会被存档）")
    print("=" * 90)
    n_save = 0
    samples = []
    for model, rows in sorted(by_model.items()):
        for v in rows:
            if v.get("save_parameter") == 1:
                n_save += 1
                if len(samples) < 15:
                    samples.append((model, v.get("_key"),
                                    v.get("draw_able_name"), v.get("parameter"),
                                    v.get("range")))
    print(f"  总数 {n_save}")
    for s in samples:
        print(f"    {s[0]:<16} {s[1]:<12} {str(s[2]):<14} param={str(s[3]):<12} range={s[4]}")

    # ⑥ 换装类（draw_able_name 含 Toggle/Off/On 等）的分布
    print("\n" + "=" * 90)
    print("⑥ 换装类 draw_able 命名分布（看游戏怎么组织换装区）")
    print("=" * 90)
    name_pat = defaultdict(int)
    for model, rows in sorted(by_model.items()):
        for v in rows:
            nm = str(v.get("draw_able_name") or "")
            if not nm:
                continue
            # 归类前缀
            for pre in ("TouchDrag", "TouchIdle", "Touch", "Toggle", "Switch"):
                if nm.startswith(pre):
                    name_pat[pre] += 1
                    break
    print(f"  {dict(name_pat)}")

    # ⑦ ougen_8 全部 TouchDrag 区列表（看 15/16/17 的邻居是什么）
    print("\n" + "=" * 90)
    print("⑦ ougen_8 的全部 TouchDrag 区（含参数与动作）")
    print("=" * 90)
    rows8 = by_model.get("ougen_8") or []
    td = []
    for v in rows8:
        nm = str(v.get("draw_able_name") or "")
        if nm.startswith("TouchDrag"):
            td.append((nm, v.get("parameter"), v.get("action_trigger"),
                       v.get("range"), v.get("save_parameter"),
                       v.get("ignore_action")))
    for t in sorted(td, key=lambda x: int("".join(ch for ch in x[0] if ch.isdigit()) or 0)):
        print(f"  {t[0]:<14} param={str(t[1]):<12} trig={json.dumps(t[2], ensure_ascii=False):<40} "
              f"range={t[3]} save={t[4]} ignore_action={t[5]}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
# -*- coding: utf-8 -*-
"""l2d_dual_shoe_truth.py — 从游戏真源找「一个互动区控制双脚」的机制（只读）。

用户判据：「游戏里是联动的，找出游戏里控制双脚联动的方法」。
⇒ 不能自己设计策略，必须从数据里找**游戏自己的机制**。

候选真源：
  H1 `listener_data.change`：格式 [mode, [动作名...], 值]，
     若一条记录能同时改多个参数，或同区有多条记录，就是联动机制
  H2 `action_trigger.action_list`：一个区播多个动作
  H3 `parts_data`：已证实是档位序列，不是部件组
  H4 同一 `draw_able_name` 下有多条 `parameter` 记录（一区多参数）

判据：对 TouchDrag17（用户说的脱鞋区），列出它在真源里的**全部**记录。
"""
import json
import os
import sys
from collections import defaultdict

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
AZ = os.path.join(ROOT, "inputs", "azdata")


def main():
    ship = sys.argv[1] if len(sys.argv) > 1 else "ougen_8"
    with open(os.path.join(AZ, "ship_l2d.json"), encoding="utf-8") as f:
        l2d = json.load(f)
    with open(os.path.join(AZ, "ship_skin_template.json"), encoding="utf-8") as f:
        skin = json.load(f)

    def paint(sid):
        return (skin.get(str(sid)) or {}).get("painting") or ""

    # 该模型的全部行
    rows = []
    for k, v in l2d.items():
        if not isinstance(v, dict):
            continue
        if paint(v.get("ship_skin_id")) != ship:
            continue
        rows.append((k, v))

    print("=" * 88)
    print(f"{ship} — 全部互动行（{len(rows)} 条）")
    print("=" * 88)

    # H4：同一个 draw 名下有几条 parameter
    by_draw = defaultdict(list)
    for k, v in rows:
        d = v.get("draw_able_name") or ""
        if not d:
            continue
        by_draw[d].append(v)

    multi = {d: vs for d, vs in by_draw.items() if len(vs) > 1}
    print(f"\nH4 一个区绑多个参数：{len(multi)} 个区")
    for d, vs in sorted(multi.items())[:12]:
        params = [str(v.get("parameter")) for v in vs]
        print(f"  {d:<18} → {params}")

    # 重点看 TouchDrag17
    print("\n" + "=" * 88)
    print("TouchDrag17（用户说的脱鞋区）的全部真源记录")
    print("=" * 88)
    hit = [v for v in by_draw.get("TouchDrag17", [])]
    if not hit:
        # 大小写/下划线变体
        for d in by_draw:
            if "drag17" in d.lower():
                hit = by_draw[d]
                print(f"  （用 {d} 匹配）")
                break
    for v in hit:
        print(f"\n  parameter    = {v.get('parameter')}")
        print(f"  range        = {v.get('range')}")
        print(f"  smooth       = {v.get('smooth')}")
        print(f"  revert       = {v.get('revert')}")
        print(f"  action_trigger = {str(v.get('action_trigger'))[:200]}")
        print(f"  ata          = {str(v.get('action_trigger_active'))[:200]}")
        print(f"  listener_data= {str(v.get('listener_data'))[:200]}")
        print(f"  relation     = {str(v.get('relation_parameter'))[:200]}")

    # H1：listener_data 的结构 —— 一条记录能否改多个参数
    print("\n" + "=" * 88)
    print("H1 listener_data 结构分析（能否一条改多个参数）")
    print("=" * 88)
    n_multi = 0
    samples = []
    for k, v in rows:
        ld = v.get("listener_data")
        if not ld:
            continue
        try:
            o = json.loads(ld) if isinstance(ld, str) else ld
        except Exception:
            continue
        if not isinstance(o, dict):
            continue
        ch = o.get("change") or []
        if len(ch) > 1:
            n_multi += 1
            if len(samples) < 8:
                samples.append((k, v.get("draw_able_name"), v.get("parameter"), ch))
    print(f"  带多条 change 的记录: {n_multi} 条")
    for s in samples:
        print(f"    id={s[0]} draw={s[1]} param={s[2]}")
        for c in s[3]:
            print(f"       {c}")

    # H2：action_list
    print("\n" + "=" * 88)
    print("H2 action_list（一个区播多个动作）")
    print("=" * 88)
    n_al = 0
    for k, v in rows:
        at = v.get("action_trigger")
        if not at:
            continue
        try:
            o = json.loads(at) if isinstance(at, str) else at
        except Exception:
            continue
        if isinstance(o, dict) and o.get("action_list"):
            n_al += 1
            if n_al <= 6:
                print(f"    draw={v.get('draw_able_name')} list={o.get('action_list')}")
    print(f"  合计 {n_al} 条")

    print("\n" + "=" * 88)
    print("结论")
    print("=" * 88)
    if multi:
        print("  ✅ 存在「一个区绑多个参数」的真源记录（H4）")
        print("     ⇒ 这就是双脚联动的机制：同一 draw 名下的多条 parameter 一起响应")
    else:
        print("  ❌ 该模型没有「一个区绑多个参数」的记录")
        print("     ⇒ 双脚联动可能靠别的机制（见上面 listener_data / action_list）")
    return 0


if __name__ == "__main__":
    sys.exit(main())

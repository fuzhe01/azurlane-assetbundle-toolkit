# -*- coding: utf-8 -*-
"""c1_semantics_check.py — 校验我对 `ignore_action` 语义的理解（只读）。

## 现象

C1 分类报 1559 条「本身 ignore_action=1 却配了 action」= 真源矛盾。
占 35%（1570 个 action 型里几乎全部）⇒ **不可能真有 1559 处矛盾**。
⇒ 更可能是我对字段语义理解错了。

## 要查清

`ignore_action` 到底管什么？三种可能：
  H1 `ignore_action=1` ⇒ 该区**不播动作**（我的假设，与数据矛盾）
  H2 `ignore_action=1` ⇒ 该区**忽略"动作播放期间的触发门控"**（即不受 ignore 黑名单限制）
  H3 `ignore_action` 是**别的维度**（如忽略 action_trigger_active 的 ignore 列表）

## 查法

对比真实数据形态：
  ① 全库 `ignore_action` 值分布
  ② `ignore_action=1` 的条目里，`action_trigger.action` 非空的比例
  ③ `ignore_action=0` 的条目里，同比例
  ④ 结合 `action_trigger_active.ignore` 看是否成对出现
"""
import json
import os
import sys
from collections import Counter, defaultdict

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
AZ = os.path.join(ROOT, "inputs", "azdata")


def load(p):
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def main():
    l2d = load(os.path.join(AZ, "ship_l2d.json")) or {}
    skin = load(os.path.join(AZ, "ship_skin_template.json")) or {}

    def paint(sid):
        return (skin.get(str(sid)) or {}).get("painting") or ""

    # ① 值分布
    dist = Counter()
    for v in l2d.values():
        if isinstance(v, dict):
            dist[v.get("ignore_action")] += 1
    print("=" * 88)
    print("① `ignore_action` 全库值分布")
    print("=" * 88)
    for k, n in dist.most_common():
        print(f"  ignore_action={k}: {n} 条")

    # ② 交叉：ignore_action × 是否有 action
    print("\n" + "=" * 88)
    print("② 交叉表：ignore_action × action_trigger.action 是否非空")
    print("=" * 88)
    cross = defaultdict(lambda: Counter())
    for v in l2d.values():
        if not isinstance(v, dict):
            continue
        ia = v.get("ignore_action")
        at = v.get("action_trigger")
        has_act = bool(isinstance(at, dict) and at.get("action"))
        has_list = bool(isinstance(at, dict) and at.get("action_list"))
        has_prm = bool(v.get("parameter")) and v.get("parameter") != "empty"
        cross[ia]["total"] += 1
        if has_act:
            cross[ia]["有action"] += 1
        if has_list:
            cross[ia]["有action_list"] += 1
        if has_prm:
            cross[ia]["有parameter"] += 1
    print(f"  {'ignore_action':<14}{'总数':>8}{'有action':>10}{'有action_list':>14}"
          f"{'有parameter':>12}")
    print("  " + "-" * 60)
    for ia in sorted(cross, key=lambda x: (x is None, x)):
        c = cross[ia]
        print(f"  {str(ia):<14}{c['total']:>8}{c['有action']:>10}"
              f"{c['有action_list']:>14}{c['有parameter']:>12}")

    # ③ 与 action_trigger_active.ignore 的关系
    print("\n" + "=" * 88)
    print("③ `ignore_action` 与 `action_trigger_active.ignore` 的关系")
    print("=" * 88)
    both = 0
    ia1_has_ata_ignore = 0
    for v in l2d.values():
        if not isinstance(v, dict):
            continue
        ia = v.get("ignore_action")
        ata = v.get("action_trigger_active")
        has_ig = bool(isinstance(ata, dict) and ata.get("ignore"))
        if ia == 1 and has_ig:
            ia1_has_ata_ignore += 1
        if ia == 1 and ata:
            both += 1
    print(f"  ignore_action=1 且 有 action_trigger_active.ignore: {ia1_has_ata_ignore}")
    print(f"  ignore_action=1 且 有 action_trigger_active（任意）: {both}")

    # ④ 具体样本：一条 ignore_action=1 但有 action 的完整条目
    print("\n" + "=" * 88)
    print("④ 样本：ignore_action=1 且有 action 的完整条目")
    print("=" * 88)
    shown = 0
    for k, v in l2d.items():
        if not isinstance(v, dict):
            continue
        if v.get("ignore_action") != 1:
            continue
        at = v.get("action_trigger")
        if not (isinstance(at, dict) and at.get("action")):
            continue
        print(f"\n  条目 {k}  draw={v.get('draw_able_name')}  "
              f"model={paint(v.get('ship_skin_id'))}")
        for f in ("ignore_action", "ignore_react", "parameter", "action_trigger",
                  "action_trigger_active", "listener_data", "mode", "limit_time"):
            val = v.get(f)
            s = json.dumps(val, ensure_ascii=False) if not isinstance(val, str) else val
            print(f"    {f:<22} {s[:120]}")
        shown += 1
        if shown >= 3:
            break

    # ⑤ 反向：有 action 但 ignore_action=0 的样本（作对照）
    print("\n" + "=" * 88)
    print("⑤ 对照：ignore_action=0 且有 action 的样本")
    print("=" * 88)
    shown = 0
    for k, v in l2d.items():
        if not isinstance(v, dict):
            continue
        if v.get("ignore_action") != 0:
            continue
        at = v.get("action_trigger")
        if not (isinstance(at, dict) and at.get("action")):
            continue
        print(f"\n  条目 {k}  draw={v.get('draw_able_name')}  "
              f"model={paint(v.get('ship_skin_id'))}")
        for f in ("ignore_action", "ignore_react", "parameter", "action_trigger",
                  "action_trigger_active"):
            val = v.get(f)
            s = json.dumps(val, ensure_ascii=False) if not isinstance(val, str) else val
            print(f"    {f:<22} {s[:120]}")
        shown += 1
        if shown >= 3:
            break

    return 0


if __name__ == "__main__":
    sys.exit(main())
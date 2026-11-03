# -*- coding: utf-8 -*-
"""l2d_state_params_scan.py — 全库扫描「被定值曲线强制写 0 的互动参数」（只读）。

目的：给出 `CONST_SKIP_PARAMS` 的**全库证据**，而不是只看一个模型。

判据（同时满足才算「该排除」）：
  C1 该参数是互动区绑定的（ship_l2d 里 draw_able_name 非空）
  C2 该参数在 motion3 里出现，且**所有**动作的定值都是同一个值（通常 0）
  C3 该参数不是姿势参数（不是 ParamAngle* / ParamBodyAngle* / ParamEyeBall* 这类）

输出：按「出现模型数」排序的参数名单，作为 CONST_SKIP_PARAMS 的候选。
"""
import json
import os
import sys
from collections import Counter, defaultdict

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
AZ = os.path.join(ROOT, "inputs", "azdata")
LIVE2D = os.path.join(ROOT, "Output", "Live2D")

# 姿势参数：绝不能排除（它们的定值就是各变体的构图）
POSTURE_PAT = ("paramangle", "parambodyangle", "parameyeball", "paramanglez",
               "paramneck", "parammouth", "parambrow", "paramcheek")


def is_posture(pid):
    low = pid.lower()
    return any(low.startswith(p) or low == p for p in POSTURE_PAT)


def main():
    with open(os.path.join(AZ, "ship_l2d.json"), encoding="utf-8") as f:
        l2d = json.load(f)
    with open(os.path.join(AZ, "ship_skin_template.json"), encoding="utf-8") as f:
        skin = json.load(f)

    def paint(sid):
        return (skin.get(str(sid)) or {}).get("painting") or ""

    # C1：模型 → 互动绑定的参数集合
    inter = defaultdict(set)
    for v in l2d.values():
        if not isinstance(v, dict):
            continue
        p = v.get("parameter")
        if not p or p in ("empty", ""):
            continue
        if not (v.get("draw_able_name") or ""):
            continue
        m = paint(v.get("ship_skin_id"))
        if m:
            inter[m].add(p)

    # C2：每个模型的 motion3 里，参数 → 定值集合
    hits = Counter()          # 参数 → 被多少个模型「全部动作恒同值」
    detail = defaultdict(list)
    scanned = 0
    for m in sorted(os.listdir(LIVE2D)):
        mdir = os.path.join(LIVE2D, m, "motion")
        if not os.path.isdir(mdir):
            continue
        want = inter.get(m)
        if not want:
            continue
        scanned += 1
        per = defaultdict(set)
        for fn in os.listdir(mdir):
            if not fn.endswith(".motion3.json") or "bak" in fn:
                continue
            try:
                with open(os.path.join(mdir, fn), encoding="utf-8") as f:
                    d = json.load(f)
            except Exception:
                continue
            for c in d.get("Curves", []):
                pid = str(c.get("Id") or "").replace("Parameters/", "")
                if pid not in want:
                    continue
                segs = c.get("Segments") or []
                if len(segs) >= 3:
                    per[pid].add(segs[2])
        for pid, vals in per.items():
            # C3
            if is_posture(pid):
                continue
            if len(vals) == 1:                 # 全部动作定值相同
                hits[pid] += 1
                if len(detail[pid]) < 4:
                    detail[pid].append((m, sorted(vals)))

    print("=" * 88)
    print(f"全库扫描：被定值曲线强制写同一值的互动参数（扫了 {scanned} 个有产物的模型）")
    print("=" * 88)
    print(f"\n{'参数':<26}{'命中模型数':>10}   样例")
    print("-" * 88)
    for pid, n in hits.most_common(40):
        ex = detail[pid][:2]
        print(f"{pid:<26}{n:>10}   {ex}")

    print("\n" + "=" * 88)
    print("结论")
    print("=" * 88)
    if hits:
        print(f"  ⚠️ {len(hits)} 个互动参数被动作曲线强制写定值")
        print("     ⇒ 这些参数的『开/关』由游戏代码控制，定值曲线把它们全部关掉，")
        print("        导致『动作前穿丝袜 → 动作播放时变光腿』（用户报告）")
        print("     ⇒ 应加入 CONST_SKIP_PARAMS")
    else:
        print("  ✅ 没有发现被强制写定值的互动参数")
    return 0


if __name__ == "__main__":
    sys.exit(main())

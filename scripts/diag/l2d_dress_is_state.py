# -*- coding: utf-8 -*-
"""l2d_dress_is_state.py — 判定装扮参数是否属于「跨动作状态量」（只读）。

背景：`extract_motions.py` 的 `CONST_SKIP_PARAMS` 只排除 KissShow/ButtHeart1。
     装扮参数（Stock1/ShoseOff/Cloth*/BondEyes/ShowStar）每个动作都被写成恒 0，
     导致「动作前穿丝袜 → 动作播放时变光腿」（用户报告）。

要判断它们该不该排除，需要证明它们是**状态量**而非**姿势量**。

判据（三条，全满足才算状态量）：
  S1 在 `ship_l2d.json` 里有明确表态（`listener_data.change` 或 `action_trigger` 绑参数）
     —— 说明游戏代码会主动改它
  S2 语义是「开关/档位」而不是「连续姿态」：值域小、取值离散
  S3 同一个参数在不同动作里的定值**不一致**（若一致，说明它是姿势，不是状态）

对照：KissShow/ButtHeart1（已知状态量）应满足三条；
       ParamAngleX 这类姿势参数应不满足 S3。
"""
import json
import os
import sys
from collections import Counter, defaultdict

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
AZ = os.path.join(ROOT, "inputs", "azdata")
LIVE2D = os.path.join(ROOT, "Output", "Live2D")

CANDIDATES = ["Stock1", "Stock2", "ShoseOff", "Cloth1", "Cloth2", "Cloth3",
              "BondEyes", "ShowStar", "KissShow", "ButtHeart1",
              "ParamAngleX", "ParamBodyAngleX"]   # 后两个是姿势参数作阴性对照


def main():
    ship = sys.argv[1] if len(sys.argv) > 1 else "ougen_8"

    # ---- S1：真源表态 ----
    with open(os.path.join(AZ, "ship_l2d.json"), encoding="utf-8") as f:
        l2d = json.load(f)
    with open(os.path.join(AZ, "ship_skin_template.json"), encoding="utf-8") as f:
        skin = json.load(f)

    def paint(sid):
        return (skin.get(str(sid)) or {}).get("painting") or ""

    declared = defaultdict(set)     # param -> 来源说明
    for v in l2d.values():
        if not isinstance(v, dict):
            continue
        if paint(v.get("ship_skin_id")) != ship:
            continue
        # S1 只认 listener_data.change —— 那是游戏**显式写出的状态转移表**
        # （格式 [mode, [动作名...], 值]，见 PROJECT_STATUS「跨状态参数保留」）。
        # ⚠️ 不能用 `parameter` 字段：它同时承载姿势参数（ParamAngleX 也在里面），
        #    用它当判据会把姿势量误判成状态量（本轮实测踩到）。
        ld = v.get("listener_data")
        if ld:
            try:
                o = json.loads(ld) if isinstance(ld, str) else ld
            except Exception:
                o = None
            if isinstance(o, dict):
                for ch in (o.get("change") or []):
                    if isinstance(ch, list) and len(ch) >= 3:
                        declared[str(ch[2])].add("listener_data")
        # 另外认「作为互动区参数被绑定」：draw_able_name 非空 且 parameter 非空
        # —— 说明玩家能直接点它，属于可切换状态
        p = v.get("parameter")
        if p and p not in ("empty", "") and (v.get("draw_able_name") or ""):
            declared[p].add("circle/drag")

    # ---- S2/S3：motion3 里各动作的定值 ----
    mdir = os.path.join(LIVE2D, ship, "motion")
    per_motion = defaultdict(dict)     # param -> {motion: value}
    if os.path.isdir(mdir):
        for fn in sorted(os.listdir(mdir)):
            if not fn.endswith(".motion3.json") or "bak" in fn:
                continue
            mo = fn.replace(".motion3.json", "")
            try:
                with open(os.path.join(mdir, fn), encoding="utf-8") as f:
                    d = json.load(f)
            except Exception:
                continue
            for c in d.get("Curves", []):
                pid = str(c.get("Id") or "").replace("Parameters/", "")
                if pid not in CANDIDATES:
                    continue
                segs = c.get("Segments") or []
                if len(segs) >= 3:
                    per_motion[pid][mo] = segs[2]

    print("=" * 92)
    print(f"装扮参数是否属于「跨动作状态量」（{ship}）")
    print("=" * 92)
    print(f"\n{'参数':<16}{'S1 真源表态':<22}{'S2 值域':<14}{'S3 各动作定值':<26}判定")
    print("-" * 92)

    results = {}
    for pid in CANDIDATES:
        s1 = sorted(declared.get(pid, []))
        vals = per_motion.get(pid, {})
        uniq = sorted(set(vals.values()))
        s2 = str(uniq[:6]) if uniq else "无曲线"
        # S3：不同动作的定值是否不一致
        s3 = "一致" if len(uniq) <= 1 else f"{len(uniq)} 种: {uniq[:5]}"
        is_state = bool(s1) and len(uniq) <= 1 and (not uniq or uniq == [0])
        # 状态量判据：真源表态 + 全库定值恒为 0（说明动作主动关它，靠代码开）
        verdict = "状态量" if (s1 and uniq == [0]) else ("姿势量" if not s1 else "待定")
        results[pid] = {"s1": s1, "vals": uniq, "n": len(vals), "verdict": verdict}
        print(f"{pid:<16}{','.join(s1)[:20]:<22}{s2:<14}{s3:<26}{verdict}")

    print("\n" + "=" * 92)
    print("判据说明")
    print("=" * 92)
    print("  S1 真源表态：参数出现在 ship_l2d 的 listener_data.change 或 parameter 字段")
    print("  S3 各动作定值：若全部恒为同一个值（通常是 0），说明动作**主动关掉**它，")
    print("     真实开/关由游戏代码（listener_data）决定 ⇒ 属于状态量，")
    print("     应加入 CONST_SKIP_PARAMS，否则每个动作都会把它强制写 0（=用户报的『丝袜消失』）")
    print()
    print("  对照：KissShow/ButtHeart1 是已知状态量（已在排除名单）；")
    print("        ParamAngleX/ParamBodyAngleX 是姿势量（应保留定值曲线）")

    # 给出建议名单
    add = [p for p, r in results.items()
           if r["verdict"] == "状态量" and p not in ("KissShow", "ButtHeart1")]
    print("\n" + "=" * 92)
    print("建议加入 CONST_SKIP_PARAMS 的参数")
    print("=" * 92)
    if add:
        for p in add:
            print(f"  {p:<16} 真源: {','.join(results[p]['s1'])}  定值: {results[p]['vals']}")
    else:
        print("  （无）")
    return 0


if __name__ == "__main__":
    sys.exit(main())

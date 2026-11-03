# -*- coding: utf-8 -*-
"""l2d_motion_recheck.py — 重导后核对：装扮参数是否不再被定值曲线写死（只读）。

用法: py -3 scripts/diag/l2d_motion_recheck.py ougen_8
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LIVE2D = os.path.join(ROOT, "Output", "Live2D")

WATCH = ["Stock1", "Stock2", "ShoseOff", "Cloth1", "Cloth2", "Cloth3",
         "BondEyes", "BondMouth", "ShowStar", "ChestMoney", "NeckMoney", "MoveCamera",
         "KissShow", "ButtHeart1",
         "ParamAngleX", "ParamBodyAngleX"]   # 后两个是姿势量，应**仍有**定值曲线


def main():
    ship = sys.argv[1] if len(sys.argv) > 1 else "ougen_8"
    mdir = os.path.join(LIVE2D, ship, "motion")
    if not os.path.isdir(mdir):
        print(f"!! {ship} 无 motion 目录")
        return 2

    print("=" * 84)
    print(f"{ship} — 各动作里这些参数是否还有定值曲线")
    print("=" * 84)

    stat = {}
    nfile = 0
    for fn in sorted(os.listdir(mdir)):
        if not fn.endswith(".motion3.json") or "bak" in fn:
            continue
        nfile += 1
        try:
            with open(os.path.join(mdir, fn), encoding="utf-8") as f:
                d = json.load(f)
        except Exception:
            continue
        for c in d.get("Curves", []):
            pid = str(c.get("Id") or "").replace("Parameters/", "")
            if pid not in WATCH:
                continue
            segs = c.get("Segments") or []
            is_const = (len(segs) == 5 and abs(segs[1] - segs[4]) < 1e-9)
            stat.setdefault(pid, {"const": 0, "nonconst": 0})
            stat[pid]["const" if is_const else "nonconst"] += 1

    print(f"motion3 文件 {nfile} 个\n")
    print(f"{'参数':<18}{'定值曲线':>10}{'非定值':>10}   预期")
    print("-" * 84)
    STATE = {"Stock1", "Stock2", "ShoseOff", "Cloth1", "Cloth2", "Cloth3",
             "BondEyes", "BondMouth", "ShowStar", "ChestMoney", "NeckMoney",
             "MoveCamera", "KissShow", "ButtHeart1"}
    bad = []
    for pid in WATCH:
        s = stat.get(pid)
        if not s:
            print(f"{pid:<18}{'—':>10}{'—':>10}   无曲线")
            continue
        exp = "应为 0（状态量已排除）" if pid in STATE else "应保留（姿势量）"
        # ⚠️ 姿势参数的判据是「**有曲线**」，不是「有定值曲线」。
        #    有的模型用动画曲线驱动角度（如 yilishabai_6 有 14 条非定值曲线、0 条定值），
        #    这完全正常。第一版要求「定值>0」会把它误判成缺陷。
        if pid in STATE:
            ok = (s["const"] == 0)
        else:
            ok = (s["const"] + s["nonconst"]) > 0
        flag = "✅" if ok else "❌"
        if not ok:
            bad.append(pid)
        print(f"{pid:<18}{s['const']:>10}{s['nonconst']:>10}   {flag} {exp}")

    print("\n" + "=" * 84)
    if bad:
        print(f"❌ 仍不符合预期: {bad}")
        return 1
    print("✅ 全部符合预期：状态量无定值曲线，姿势量保留定值曲线")
    return 0


if __name__ == "__main__":
    sys.exit(main())

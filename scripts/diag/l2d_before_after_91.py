# -*- coding: utf-8 -*-
"""l2d_before_after_91.py — 对比改动前备份与当前产物，确认 P91/P97 缺口是否我引入（只读）。"""
import glob
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CUR = os.path.join(ROOT, "Output", "Live2D", "ougen_8", "motion")
BAKS = sorted(glob.glob(os.path.join(ROOT, ".diag", "_motion_bak_*")))
W = ["Param91", "Param97", "Param352", "Param494", "Param500"]


def info(path):
    try:
        with open(path, encoding="utf-8") as f:
            j = json.load(f)
    except Exception:
        return None
    ids = [str(c.get("Id") or "").replace("Parameters/", "") for c in j.get("Curves", [])]
    return len(j.get("Curves", [])), ids


def main():
    names = ["idle", "idle2", "idle3", "idle4", "idle5", "idle6", "idle7",
             "idle8", "idle9", "idle10", "idle11", "idle12", "idle13"]

    sources = []
    if BAKS:
        sources.append(("改动前", BAKS[-1]))
    sources.append(("当前", CUR))

    for label, d in sources:
        print("=" * 78)
        print(f"{label}: {d}")
        print("=" * 78)
        print(f"{'待机':<10}{'曲线数':>8}  " + "  ".join(f"{p.replace('Param','P'):<6}" for p in W))
        print("-" * 78)
        for n in names:
            r = info(os.path.join(d, n + ".motion3.json"))
            if r is None:
                print(f"{n:<10}  (无文件)")
                continue
            cnt, ids = r
            cells = [(("有 " + ("定" if False else "")) if p in ids else "—") for p in W]
            print(f"{n:<10}{cnt:>8}  " + "  ".join(f"{c:<6}" for c in cells))
        print()

    # 结论
    print("=" * 78)
    print("判定")
    print("=" * 78)
    if BAKS:
        old_missing, new_missing = [], []
        for n in names:
            ro = info(os.path.join(BAKS[-1], n + ".motion3.json"))
            rn = info(os.path.join(CUR, n + ".motion3.json"))
            if ro is None or rn is None:
                continue
            for p in ("Param91", "Param97"):
                if p not in ro[1]:
                    old_missing.append((n, p))
                if p not in rn[1]:
                    new_missing.append((n, p))
        print(f"  改动前缺 P91/P97 的 (待机,参数) 组合: {len(old_missing)}")
        print(f"  当前缺的: {len(new_missing)}")
        added = set(new_missing) - set(old_missing)
        removed = set(old_missing) - set(new_missing)
        if added:
            print(f"  ⚠️ **我新增的缺口**: {sorted(added)}")
        if removed:
            print(f"  ✅ 我补上的: {sorted(removed)}")
        if not added and not removed:
            print("  ✅ 完全一致 ⇒ 这个缺口**不是我引入的**，是原有缺陷")
    else:
        print("  没有备份，无法对比")
    return 0


if __name__ == "__main__":
    sys.exit(main())
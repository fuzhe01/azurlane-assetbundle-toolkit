# -*- coding: utf-8 -*-
"""l2d_idle_curve_coverage.py — 各待机的曲线覆盖对比，定位 T3（臀部特写件遮挡）（只读）。

已确认（l2d_parts_in_all_containers.py）：
  · 三容器合计 == genericBindings（55/55 对齐）⇒ 下标空间可信
  · 全部 23326 个 path 都解析为 `Parameters/`，**0 个未解析** ⇒ `Parts/` 确实 0 条
  · 全部 310 个 `CubismPart` 的初始 `Opacity` 都是 **1.0** ⇒ 不承载「默认隐藏」

⇒ 部件可见性**不走** clip，也**不在** CubismPart 初始值里。
   那么「臀部特写件在别的待机里还在」只能是**参数保持**造成的
   （Cubism motion 是叠加/保持语义：没曲线的参数不动）。

本脚本对比：
  ① 每个 idle 变体的曲线数（哪些是「全量覆盖」，哪些是「稀疏」）
  ② `idle9` 独有的构图参数，在其它待机里**是否有曲线**
     —— 没曲线的参数会**保持 idle9 的值** ⇒ 这就是遮挡的机制
"""
import json
import os
import sys
from collections import Counter, defaultdict

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LIVE2D = os.path.join(ROOT, "Output", "Live2D")


def curves_of(path):
    """返回 {参数名: (是否定值, 末值)}。"""
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
    except Exception:
        return None
    out = {}
    for c in d.get("Curves", []):
        pid = str(c.get("Id") or "").replace("Parameters/", "")
        segs = c.get("Segments") or []
        is_const = (len(segs) == 5 and abs(segs[1] - segs[4]) < 1e-9)
        last = segs[-1] if segs else None
        out[pid] = (is_const, last)
    return out


def main():
    ship = sys.argv[1] if len(sys.argv) > 1 else "ougen_8"
    mdir = os.path.join(LIVE2D, ship, "motion")
    if not os.path.isdir(mdir):
        print(f"!! 无 {mdir}")
        return 2

    # ===== ① 各 idle 变体的曲线数 =====
    print("=" * 92)
    print("① 各待机（idle*）的曲线覆盖")
    print("=" * 92)
    rows = []
    for fn in sorted(os.listdir(mdir)):
        if not fn.endswith(".motion3.json") or "bak" in fn:
            continue
        name = fn.replace(".motion3.json", "")
        if not name.startswith("idle"):
            continue
        c = curves_of(os.path.join(mdir, fn))
        if c is None:
            continue
        n_const = sum(1 for v in c.values() if v[0])
        rows.append((name, len(c), n_const, len(c) - n_const))
    print(f"{'待机':<12}{'曲线总数':>10}{'定值':>8}{'动画':>8}   说明")
    print("-" * 92)
    for name, tot, nc, na in sorted(rows, key=lambda x: -x[1]):
        note = ""
        if tot >= 500:
            note = "★ 全量覆盖"
        elif tot <= 150:
            note = "稀疏（多数参数靠保持）"
        print(f"{name:<12}{tot:>10}{nc:>8}{na:>8}   {note}")

    # ===== ② idle9 构图参数在其它待机里有没有曲线 =====
    print("\n" + "=" * 92)
    print("② `idle9` 的参数，在其它待机里是否有曲线")
    print("=" * 92)

    if "idle9" not in [r[0] for r in rows]:
        print("  !! 没有 idle9")
        return 0

    i9 = curves_of(os.path.join(mdir, "idle9.motion3.json"))
    others = {}
    for r in rows:
        n = r[0]
        if n == "idle9":
            continue
        others[n] = curves_of(os.path.join(mdir, n + ".motion3.json"))

    # 关键：idle9 有、但某个待机没有的参数 ⇒ 会保持 idle9 的值
    print(f"\nidle9 共 {len(i9)} 条曲线。逐个待机看「idle9 有而它没有」的数量：")
    print(f"{'待机':<12}{'缺少 idle9 参数数':>18}{'占比':>8}")
    print("-" * 92)
    missing_by_idle = {}
    for n, c in sorted(others.items()):
        if c is None:
            continue
        miss = [p for p in i9 if p not in c]
        missing_by_idle[n] = miss
        pct = len(miss) / max(1, len(i9)) * 100
        print(f"{n:<12}{len(miss):>18}{pct:>7.1f}%")

    # ===== ③ 这些「缺少的参数」里，哪些是 idel9 的非零定值（=构图参数）=====
    print("\n" + "=" * 92)
    print("③ idle9 里**非零定值**的参数（这些是「构图」；缺曲线就会保持下来）")
    print("=" * 92)
    nonzero = {}
    for p, (is_const, last) in i9.items():
        if is_const and last is not None and abs(last) > 0.01:
            nonzero[p] = last
    print(f"  idle9 的非零定值参数 {len(nonzero)} 个：")
    items = sorted(nonzero.items(), key=lambda x: -abs(x[1]))
    for p, v in items[:30]:
        # 统计它在多少个其它待机里完全没有曲线
        n_missing = sum(1 for c in others.values() if c is not None and p not in c)
        print(f"    {p:<14} 值={v:<8} 在 {n_missing}/{len(others)} 个待机里无曲线")

    # ===== ④ 结论 =====
    print("\n" + "=" * 92)
    print("④ 判定")
    print("=" * 92)
    # 找一个「全量覆盖」的待机（如果有）与稀疏待机对比
    full = [r[0] for r in rows if r[1] >= 500]
    sparse = [r[0] for r in rows if r[1] <= 150]
    print(f"  全量覆盖的待机（≥500 条）: {full or '（无）'}")
    print(f"  稀疏待机（≤150 条）: {sparse or '（无）'}")
    if full and sparse:
        print(f"\n  ⇒ 播「全量覆盖」的待机会把 idle9 的构图参数**覆盖掉**（安全）")
        print(f"  ⇒ 播「稀疏」待机时那些参数**保持 idle9 的值**（可能残留遮挡）")
        print(f"  ⇒ 这解释了 T3「播非 idle8/9 待机时被臀部特写件遮挡」")
    # 哪些待机一个非零构图参数都没覆盖
    zero_cov = []
    for n, c in others.items():
        if c is None:
            continue
        covered = sum(1 for p in nonzero if p in c)
        if covered < len(nonzero) * 0.3:
            zero_cov.append((n, covered, len(nonzero)))
    if zero_cov:
        print(f"\n  ⚠️ 这些待机覆盖的 idle9 非零构图参数不足 30%：")
        for n, cov, tot in zero_cov:
            print(f"     {n:<12} 只覆盖 {cov}/{tot}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
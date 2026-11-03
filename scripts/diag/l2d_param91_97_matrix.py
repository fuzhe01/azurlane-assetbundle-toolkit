# -*- coding: utf-8 -*-
"""l2d_param91_97_matrix.py — Param91/97 在各待机里的取值矩阵（只读）。

背景（T3 定位）：
  `idle9` 的非零构图参数里：
    Param494/500/502/506 → 12 个待机**全部有曲线**（会被覆盖，安全）
    **Param91 → 7/12 个待机无曲线**
    **Param97 → 8/12 个待机无曲线**
  PROJECT_STATUS §2.5 记载：「Param91/97/352 只有 touch_idle14 写 1」
  且 idle9 的构图 = Param494/500/91/97/352 = 1（臀部特写）

  ⇒ 播「没有 Param91/97 曲线」的待机时，这两个参数**保持 idle9 的 1**
    ⇒ 臀部特写件继续显示 = 用户报的 T3「被遮挡」

本脚本输出完整矩阵：每个待机 × Param91/97/352/494/500/502/506 的「有曲线？值多少」
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LIVE2D = os.path.join(ROOT, "Output", "Live2D")

WATCH = ["Param91", "Param97", "Param352", "Param494", "Param500", "Param502", "Param506",
         "Param163", "Param144"]


def curves_of(path):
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

    # 收集所有 idle* 与关键动作
    targets = []
    for fn in sorted(os.listdir(mdir)):
        if not fn.endswith(".motion3.json") or "bak" in fn:
            continue
        name = fn.replace(".motion3.json", "")
        if name.startswith("idle") or name in ("touch_idle14", "touch_drag1", "mail"):
            c = curves_of(os.path.join(mdir, fn))
            if c is not None:
                targets.append((name, c))

    print("=" * 104)
    print("参数 × 待机 矩阵（单元格 = 「有无曲线 / 值」；**无曲线 = 保持上值**）")
    print("=" * 104)

    # 表头
    hdr = f"{'待机/动作':<14}" + "".join(f"{p.replace('Param','P'):>10}" for p in WATCH)
    print(hdr)
    print("-" * 104)

    # 按 idle 序号排序（idle, idle2, idle3...idle13）
    def sortkey(n):
        if n == "idle":
            return (0, 0)
        if n.startswith("idle"):
            try:
                return (1, int(n[4:]))
            except ValueError:
                return (1, 99)
        return (2, n)
    targets.sort(key=lambda x: sortkey(x[0]))

    danger = {}
    for name, c in targets:
        cells = []
        n_missing = 0
        for p in WATCH:
            if p not in c:
                cells.append("  —  ")
                if p in ("Param91", "Param97"):
                    n_missing += 1
            else:
                is_const, last = c[p]
                mark = "" if is_const else "*"
                cells.append(f"{last:>6.2f}{mark}")
        line = f"{name:<14}" + "".join(f"{x:>10}" for x in cells)
        if n_missing:
            line += f"   ⚠️ 缺 P91/P97 各 {n_missing}/2"
        print(line)
        danger[name] = n_missing

    print("\n  图例：`—` = 该待机**没有这条曲线**（参数保持上一个动作的值）；")
    print("        `*` = 该曲线是动画（非定值）")

    print("\n" + "=" * 104)
    print("判定")
    print("=" * 104)

    # idle9 是「臀部特写」基准
    i9 = dict(targets).get("idle9") or {}
    print(f"  idle9（臀部特写基准）: "
          f"P91={'有' if 'Param91' in i9 else '无'} / "
          f"P97={'有' if 'Param97' in i9 else '无'}")
    if "Param91" in i9:
        print(f"    P91 值 = {i9['Param91'][1]}")
    if "Param97" in i9:
        print(f"    P97 值 = {i9['Param97'][1]}")

    risky = [n for n, k in danger.items() if k > 0 and n.startswith("idle")]
    safe = [n for n, k in danger.items() if k == 0 and n.startswith("idle")]
    print(f"\n  ⚠️ 缺 P91/P97 的待机（播它们时若前一个是 idle9，臀部特写件会残留）：")
    for n in risky:
        print(f"     {n}")
    print(f"\n  ✅ 有 P91/P97 曲线的待机（会把构图正确覆盖）：")
    for n in safe:
        print(f"     {n}")

    print(f"\n  ⇒ 修法方向（未实施）：")
    print(f"     ① 给缺 P91/P97 的待机补这两条定值曲线（但会改变源模型的构图，需谨慎）")
    print(f"     ② 或在**前端**做「切待机变体时，把上一变体的非零构图参数清零」")
    print(f"        —— 但 PROJECT_STATUS §134 记载：`_writeDefaults` 因清掉 idle9 自己的")
    print(f"          构图参数被删过一次；要区分「清别人的」与「保自己的」")
    print(f"     ③ 或按 §2.5 记载的 `change_in`/`change_out`（空 clip + WriteDefaultValues）")
    print(f"        —— 但那与另一会话正在改的 `saveParameters` 拦截重叠，需协调")

    return 0


if __name__ == "__main__":
    sys.exit(main())
# -*- coding: utf-8 -*-
"""l2d_stock102_link.py — 查 Stock1/Stock2 与 Param102 的运行时联动（只读，CDP）。

已确认：
  · Param102【丝袜切换】全库 0 条互动绑定，但被 47 个动作驱动（定值 0）
  · Stock1【屁股丝袜on】绑 TouchDrag15、Stock2【全丝袜off】绑 TouchDrag16
  · Param102 单独改画面 28.39%，Stock1 改 23.22%，两者有叠加

问题：玩家点 Stock1=on 之后，游戏里 Param102 会怎么变？
      若游戏代码同时设了 Param102，那我们就该联动；若没设，那就是各画各的。

判据（只读，不猜）：
  ① 读当前 Stock1 / Stock2 / Param102 的值
  ② 遍历 55 个动作，看每个动作**播完后**这三个参数各自停在哪
     （用「动作曲线末值」直接算，不用跑动画）
  ③ 找规律：Stock1=1 时 Param102 通常是多少？
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LIVE2D = os.path.join(ROOT, "Output", "Live2D")


def main():
    ship = sys.argv[1] if len(sys.argv) > 1 else "ougen_8"
    mdir = os.path.join(LIVE2D, ship, "motion")
    if not os.path.isdir(mdir):
        print(f"!! 无 {mdir}")
        return 2

    WATCH = ["Stock1", "Stock2", "Param102", "Param500", "Param506"]
    rows = []
    for fn in sorted(os.listdir(mdir)):
        if not fn.endswith(".motion3.json") or "bak" in fn:
            continue
        name = fn.replace(".motion3.json", "")
        try:
            with open(os.path.join(mdir, fn), encoding="utf-8") as f:
                d = json.load(f)
        except Exception:
            continue
        vals = {}
        for c in d.get("Curves", []):
            pid = str(c.get("Id") or "").replace("Parameters/", "")
            if pid not in WATCH:
                continue
            segs = c.get("Segments") or []
            # 末值 = 最后一段的终值
            last = segs[-1] if segs else None
            is_const = (len(segs) == 5 and abs(segs[1] - segs[4]) < 1e-9)
            vals[pid] = (last, is_const)
        rows.append((name, vals))

    print("=" * 92)
    print(f"{ship} — 各动作里 Stock1 / Stock2 / Param102 的末值")
    print("=" * 92)
    print(f"{'动作':<18}{'Stock1':<16}{'Stock2':<16}{'Param102':<16}{'说明'}")
    print("-" * 92)

    no_curve = []
    for name, vals in rows:
        def fmt(k):
            if k not in vals:
                return "无曲线"
            v, isc = vals[k]
            return f"{v}{'(定)' if isc else '(动)'}"
        note = ""
        # 标记用户报的三个动作
        if name in ("touch_drag1", "touch_drag2", "touch_drag3"):
            note = "★用户报告问题"
        elif name.startswith("idle"):
            note = "待机"
        if "Param102" not in vals:
            no_curve.append(name)
        print(f"{name:<18}{fmt('Stock1'):<16}{fmt('Stock2'):<16}{fmt('Param102'):<16}{note}")

    print("\n" + "=" * 92)
    print("统计")
    print("=" * 92)
    has102 = [n for n, v in rows if "Param102" in v]
    v0 = [n for n, v in rows if "Param102" in v and v["Param102"][0] == 0]
    v1 = [n for n, v in rows if "Param102" in v and v["Param102"][0] == 1]
    print(f"  有 Param102 曲线的动作: {len(has102)} / {len(rows)}")
    print(f"    末值 = 0 : {len(v0)}")
    print(f"    末值 = 1 : {len(v1)}")
    print(f"  无 Param102 曲线的动作: {len(no_curve)}")
    if no_curve:
        print(f"    {no_curve[:12]}")

    hasS1 = [n for n, v in rows if "Stock1" in v]
    print(f"\n  有 Stock1 曲线的动作: {len(hasS1)} / {len(rows)}")
    if hasS1:
        print(f"    {hasS1[:8]}")

    print("\n" + "=" * 92)
    print("结论")
    print("=" * 92)
    if len(v0) > 0 and len(v1) == 0:
        print("  ⚠️ 所有动作的 Param102 定值都是 0 ⇒ 若 Param102 是丝袜开关，")
        print("     那么每个动作都会把丝袜关掉（与用户报告一致）")
        print("  ⇒ 但它**不是**互动参数（ship_l2d 0 条记录），不能按互动参数排除。")
        print("     需要判断：Param102 是「姿势构图」还是「跨动作状态」。")
    elif len(v1) > 0:
        print(f"  有的动作 Param102=1：{v1[:6]}")
        print("  ⇒ 它是各动作自己的构图，不该排除。")
    return 0


if __name__ == "__main__":
    sys.exit(main())

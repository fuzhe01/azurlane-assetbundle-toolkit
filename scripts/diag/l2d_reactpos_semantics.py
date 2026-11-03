# -*- coding: utf-8 -*-
"""l2d_reactpos_semantics.py — 判定 `react_pos_x/y` 的真实语义（只读）。

候选假设（必须逐条证伪，不能猜）：
  H1 = 「鼠标跟随增益」，与 CubismLookParameter.Factor 同义
  H2 = 「点击反应的目标偏移量」（点一下，参数往这个方向推这么多）
  H3 = 「反应位置在画布上的坐标」
  H4 = 「拖动灵敏度」

判据：
  · 若 H1：react_pos 与 look.Factor 应**逐参数相等**（至少高度相关）
  · 若 H2：react_pos 应落在该参数 range 内，且与 range 成比例
  · 若 H3：值应是画布坐标量级（几百），且 x/y 成对出现
  · 若 H4：应与 offset_x/offset_y 同现

同时统计：哪些参数有 react_pos、它们是否也出现在 look 表里。
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
AZ = os.path.join(ROOT, "inputs", "azdata")
GAL = os.path.join(ROOT, "Output", "gallery_v2")


def main():
    with open(os.path.join(AZ, "ship_l2d.json"), encoding="utf-8") as f:
        l2d = json.load(f)
    with open(os.path.join(AZ, "ship_skin_template.json"), encoding="utf-8") as f:
        skin = json.load(f)
    meta_path = os.path.join(GAL, "l2d_runtime_meta.json")
    meta = {}
    if os.path.isfile(meta_path):
        with open(meta_path, encoding="utf-8") as f:
            meta = json.load(f)

    def paint(sid):
        return (skin.get(str(sid)) or {}).get("painting") or ""

    # 收集 react_pos 行
    rows = []
    for v in l2d.values():
        if not isinstance(v, dict):
            continue
        rx = v.get("react_pos_x")
        ry = v.get("react_pos_y")
        if str(rx) in ("0", "", "None") and str(ry) in ("0", "", "None"):
            continue
        rows.append({
            "model": paint(v.get("ship_skin_id")),
            "param": v.get("parameter"),
            "draw": v.get("draw_able_name"),
            "rx": rx, "ry": ry,
            "range": v.get("range"),
            "offset_x": v.get("offset_x"),
            "offset_y": v.get("offset_y"),
            "mode": v.get("mode"),
        })

    print(f"== 有 react_pos 的行: {len(rows)}\n")

    # 统计 react_pos 与 range 的关系（H2）
    print("=" * 80)
    print("H2 检验：react_pos 是否落在 range 内、是否与 range 成比例")
    print("=" * 80)
    in_range = out_range = 0
    ratios = []
    for r in rows:
        rg = r["range"]
        if not (isinstance(rg, list) and len(rg) == 2):
            continue
        lo, hi = rg
        span = hi - lo
        if span <= 0:
            continue
        for val, axis in ((r["rx"], "x"), (r["ry"], "y")):
            try:
                val = float(val)
            except (TypeError, ValueError):
                continue
            if val == 0:
                continue
            if lo <= val <= hi:
                in_range += 1
            else:
                out_range += 1
            ratios.append(round(val / span, 4))
    print(f"  落在 range 内: {in_range} / 落在 range 外: {out_range}")
    if ratios:
        import statistics
        print(f"  val/span 比例：min={min(ratios)} max={max(ratios)} "
              f"中位={statistics.median(ratios):.4f}")
        from collections import Counter
        c = Counter(ratios)
        print(f"  最常见比例: {c.most_common(5)}")

    # H1 检验：与 look.Factor 对比
    print("\n" + "=" * 80)
    print("H1 检验：react_pos 是否 == CubismLookParameter.Factor")
    print("=" * 80)
    same = diff = 0
    samples = []
    for r in rows:
        m = (r["model"] or "").lower()
        e = meta.get(m) or {}
        look = {it["param"]: it["factor"] for it in (e.get("look") or [])}
        p = r["param"]
        if p not in look:
            continue
        for val, axis in ((r["rx"], "x"), (r["ry"], "y")):
            try:
                val = float(val)
            except (TypeError, ValueError):
                continue
            if val == 0:
                continue
            f = look[p]
            if abs(val - f) < 1e-6:
                same += 1
            else:
                diff += 1
                if len(samples) < 8:
                    samples.append((m, p, axis, val, f))
    print(f"  与 look.Factor 相等: {same} / 不等: {diff}")
    for s in samples:
        print(f"    {s[0]:<16} {s[1]:<20} {s[2]} react_pos={s[3]} look.Factor={s[4]}")

    # H4 检验：是否与 offset 同现
    print("\n" + "=" * 80)
    print("H4 检验：react_pos 是否与 offset_x/offset_y 同现（拖动灵敏度）")
    print("=" * 80)
    with_off = sum(1 for r in rows
                   if str(r.get("offset_x")) not in ("0", "", "None")
                   or str(r.get("offset_y")) not in ("0", "", "None"))
    print(f"  同时有 offset 的行: {with_off} / {len(rows)}")

    # H3 检验：值量级
    print("\n" + "=" * 80)
    print("H3 检验：值是否是画布坐标量级（几百）")
    print("=" * 80)
    vals = []
    for r in rows:
        for val in (r["rx"], r["ry"]):
            try:
                v = float(val)
            except (TypeError, ValueError):
                continue
            if v != 0:
                vals.append(v)
    if vals:
        print(f"  取值范围: min={min(vals)} max={max(vals)} "
              f"（画布坐标应为数百量级）")

    # 参数名单
    print("\n" + "=" * 80)
    print("有 react_pos 的参数清单（按出现次数）")
    print("=" * 80)
    from collections import Counter
    c = Counter(r["param"] for r in rows if r["param"] and r["param"] != "empty")
    for p, n in c.most_common(20):
        print(f"  {p:<28}{n}")

    print("\n" + "=" * 80)
    print("结论")
    print("=" * 80)
    if out_range == 0 and in_range > 0:
        print("  ✅ 全部落在 range 内 ⇒ 支持 H2（点击/拖动反应的目标偏移量）")
    if same > 0 and diff == 0:
        print("  ✅ 与 look.Factor 全等 ⇒ 支持 H1（跟随增益）")
    if max(vals or [0]) < 100:
        print("  ❌ 值远小于画布坐标 ⇒ 排除 H3")
    return 0


if __name__ == "__main__":
    sys.exit(main())

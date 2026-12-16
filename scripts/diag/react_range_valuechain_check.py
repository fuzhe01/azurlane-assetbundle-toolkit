#!/usr/bin/env python3
"""react 反应路径量程钳制 —— 取值链静态预检（DoD 6.6）。

目的：改页面代码之前，把「react_pos 目标值 → 皮肤 l2d_para_range → 钳制后值」
     这条链每一级的实际值打出来，证明：
       ① 字段存在（react_pos_x / react_pos_y，键存在 ≠ 值非 0）
       ② 参数名可取（row.param）
       ③ 量程表可命中（ship_para_range[模型][参数] = [lo, hi]）
       ④ 代入 clamp 的消费结果
     并给出阳性 / 阴性判据：
       · 阳性：量程表加载，luyijiushi_4 的 4 个目标值被钳
       · --negate：模拟「量程表未加载 = 缺陷态」，被钳数必须为 0（判据变红）

链（对应页面实现）：
  ship_l2d_map.json 的 react_pos 行
    → row.react_pos_x / react_pos_y（0 视为该轴未设置）
    → row.param
    → ship_para_range.json[模型][参数] = [lo, hi]（真源 live2dpainting.lua:169-175）
    → reactRangeClamp(v) = min(max(v, lo), hi)（真源 C# FixedReactRange @0x3B83D97）

⚠️ 通道隔离：本脚本只管 react 反应通道；look 鼠标跟随用 moc3 自身 min/max，
   另有 look_overflow_valuechain.py，两条通道的越界不可混判。

用法：py -3 scripts/diag/react_range_valuechain_check.py [--negate]
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MAP = os.path.join(ROOT, "Output", "gallery_v2", "ship_l2d_map.json")
RANGE = os.path.join(ROOT, "Output", "gallery_v2", "ship_para_range.json")


def clamp(v, lo, hi):
    if v < lo:
        return lo
    if v > hi:
        return hi
    return v


def main():
    negate = "--negate" in sys.argv
    rows_map = json.load(open(MAP, encoding="utf-8"))
    ranges = {} if negate else json.load(open(RANGE, encoding="utf-8"))
    tag = "（--negate 视为未加载）" if negate else ""
    print(f"① 数据源：ship_l2d_map {len(rows_map)} 模型；ship_para_range {len(ranges)} 模型{tag}")
    print()

    n_rows = 0
    n_models = set()
    n_x_key = n_y_key = 0
    hit_rows = 0
    miss_rows = 0
    chains = []

    for model, rows in rows_map.items():
        for row in rows:
            # ② 字段存在性：用键存在判定，不用 `== undefined` 口径
            hx = "react_pos_x" in row
            hy = "react_pos_y" in row
            if hx:
                n_x_key += 1
            if hy:
                n_y_key += 1
            x = row.get("react_pos_x")
            y = row.get("react_pos_y")
            if not isinstance(x, (int, float)) and not isinstance(y, (int, float)):
                continue
            if (not x) and (not y):       # 0 = 该轴未设置（真源 live2ddrag.lua:53-54）
                continue
            n_rows += 1
            n_models.add(model)

            # ③ 参数名
            param = row.get("param")
            if not param:
                continue

            # ④ 量程查表（缺表 = 缺陷态，直通）
            rg = (ranges.get(model) or {}).get(param)
            if not rg or len(rg) < 2:
                miss_rows += 1
                continue
            hit_rows += 1
            lo, hi = float(rg[0]), float(rg[1])

            # ⑤ 代入消费逻辑：极端幅度 = |系数|（连续跟随 eyeT=±1 / 点击目标即系数）
            for axis, raw_signed in (("x", x), ("y", y)):
                if not raw_signed:
                    continue
                amp = abs(float(raw_signed))
                out_pos = clamp(amp, lo, hi)
                out_neg = clamp(-amp, lo, hi)
                over = (amp > hi + 1e-9) or (-amp < lo - 1e-9)
                chains.append({
                    "model": model, "param": param, "axis": axis,
                    "raw": amp, "lo": lo, "hi": hi,
                    "out_pos": out_pos, "out_neg": out_neg,
                    "clamped": over,
                })

    print(f"② react_pos 行 {n_rows} / 模型 {len(n_models)}；"
          f"含 react_pos_x 键 {n_x_key} 行 / 含 react_pos_y 键 {n_y_key} 行")
    print(f"③ 命中量程 {hit_rows} 行；未命中（含量程表未加载）{miss_rows} 行")
    print()
    print("④ 取值链明细（模型 | 参数 | 轴 | raw 幅度 | [lo,hi] | clamp(+raw) / clamp(-raw) | 判定）")
    for c in sorted(chains, key=lambda c: (not c["clamped"], -c["raw"])):
        flag = "CLAMP" if c["clamped"] else "ok"
        print(f"  {c['model']:<18s} {c['param']:<18s} {c['axis']} "
              f"raw={c['raw']:<8g} [{c['lo']:g},{c['hi']:g}] "
              f"-> +{c['out_pos']:g} / {c['out_neg']:g}  [{flag}]")
    print()

    clamped_n = sum(1 for c in chains if c["clamped"])
    print(f"⑤ 判据：被钳制的 react 目标值 = {clamped_n} 处；命中量程参数行 = {hit_rows}")

    # 显式样本：阳性（luyijiushi_4）+ 不误伤（jian_3 / qianjian_2）
    sanity = [
        ("luyijiushi_4", "ParamEyeBallX", 10.0, 0.5),
        ("luyijiushi_4", "ParamBodyAngleX", 10.0, 5.0),
        ("jian_3", "ParamAngleX", 5.0, 5.0),
        ("qianjian_2", "ParamBodyAngleX", 1.0, 1.0),
    ]
    print()
    print("⑥ 样本断言（模型 | 参数 | raw | 期望 | 实际 | 结果）")
    all_sample_ok = True
    for model, param, raw, expect in sanity:
        rg = (ranges.get(model) or {}).get(param)
        got = clamp(raw, float(rg[0]), float(rg[1])) if rg else raw
        want = raw if negate else expect
        ok = (got == want)
        all_sample_ok = all_sample_ok and ok
        print(f"  {model:<18s} {param:<18s} raw={raw:<6g} "
              f"expect={want:<6g} got={got:<6g} [{'PASS' if ok else 'FAIL'}]")

    if negate:
        ok = (clamped_n == 0 and hit_rows == 0 and all_sample_ok)
        print()
        print(f"   阴性对照结论：{'PASS — 判据变红（量程表未加载时无钳制，缺陷复现）' if ok else 'FAIL — 阴性态未复现缺陷'}")
        return 0 if ok else 1

    ok = (clamped_n > 0 and hit_rows > 0 and all_sample_ok)
    print()
    print(f"   阳性结论：{'PASS — 取值链通且存在实际钳制' if ok else 'FAIL — 无钳制，链可能断'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

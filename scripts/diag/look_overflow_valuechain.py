#!/usr/bin/env python3
"""look 越界 22 处 —— 取值链静态预检（DoD 6.6）。

目的：在改页面代码**之前**，把「22 处越界」这条链每一级实际值打出来，
      确认它们确实来自 look 通道、且夹紧口径（moc3 min/max）与代码一致。

链：
  ① look 表（l2d_runtime_meta.json 的 look 段，缺则 LOOK_DEFAULT 六参数 30/10/1）
  ② eyeT 归一化鼠标坐标 ∈ [-1,1]
  ③ v = eyeT * factor
  ④ 夹紧 rg = prange(param, factor) = core.getParameter{Min,Max}ById → moc3 min/max
     取不到才回落 [-factor, factor]
  ⑤ 判定：|v| 越过 moc3 [min,max] 的实例

数据源：Output/gallery_v2/moc3_param_ranges.json（264 模型，moc3 参数表）
发布：py -3 scripts/diag/look_overflow_valuechain.py [--negate]
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RANGES = os.path.join(ROOT, "Output", "gallery_v2", "moc3_param_ranges.json")
META = os.path.join(ROOT, "Output", "gallery_v2", "l2d_runtime_meta.json")

LOOK_DEFAULT = [
    {"param": "ParamAngleX", "axis": "X", "factor": 30},
    {"param": "ParamAngleY", "axis": "Y", "factor": 30},
    {"param": "ParamBodyAngleX", "axis": "X", "factor": 10},
    {"param": "ParamBodyAngleY", "axis": "Y", "factor": 10},
    {"param": "ParamEyeBallX", "axis": "X", "factor": 1},
    {"param": "ParamEyeBallY", "axis": "Y", "factor": 1},
]


def main():
    negate = "--negate" in sys.argv
    ranges = json.load(open(RANGES, encoding="utf-8"))
    meta = {}
    if os.path.exists(META):
        meta = json.load(open(META, encoding="utf-8"))
    print(f"① 数据源：moc3_param_ranges {len(ranges)} 模型；meta {len(meta)} 模型")

    over = []      # 越界实例
    covered = 0    # 有 moc3 量程可用的 (model,param)
    fallback = 0   # 参数不在 moc3 表 ⇒ 回落 [-factor,factor]
    total = 0
    per_param = {}

    for model, params in ranges.items():
        m = meta.get(model) or {}
        look = m.get("look") or LOOK_DEFAULT
        for it in look:
            pid = it.get("param")
            if not pid:
                continue
            total += 1
            f = it.get("factor") if isinstance(it.get("factor"), (int, float)) and it["factor"] > 0 else 1
            pr = params.get(pid)
            if pr is None:
                fallback += 1
                lo, hi = -f, f
            else:
                lo, hi = float(pr["min"]), float(pr["max"])
                covered += 1
            # eyeT = ±1 是设计上限（pointermove 已 clamp），故 v ∈ [-f, f]
            vmax = f  # 正向极端
            vmin = -f
            # ④ 夹紧后
            cvmax = min(vmax, hi)
            cvmin = max(vmin, lo)
            # ⑤ 越界判定：请求值超出 moc3 量程（夹紧前）即「被钳」
            clamped = (vmax > hi) or (vmin < lo)
            ratio = (vmax / hi) if hi > 0 else float("inf")
            per_param.setdefault(pid, {"n": 0, "band": (lo, hi), "factor": f, "over": 0})
            per_param[pid]["n"] += 1
            if clamped:
                per_param[pid]["over"] += 1
                over.append({
                    "model": model, "param": pid, "factor": f,
                    "moc3": (lo, hi), "want": (vmin, vmax),
                    "got": (cvmin, cvmax), "ratio": ratio,
                })

    print(f"③ look 条目总数 {total}；有 moc3 量程 {covered}；回落 [-f,f] {fallback}")
    print()
    print("④ 每参数汇总（参数 | 出现次数 | moc3 量程 | factor | 越界次数 | 比值）")
    for pid, d in sorted(per_param.items(), key=lambda kv: -kv[1]["over"]):
        lo, hi = d["band"]
        r = (d["factor"] / hi) if hi > 0 else float("inf")
        print(f"  {pid:18s} n={d['n']:3d}  moc3=[{lo:9.3f},{hi:9.3f}]  factor={d['factor']:<5g} "
              f"over={d['over']:3d}  比值={r:.3f}x")
    print()
    print(f"⑤ 越界（夹紧前请求值超出 moc3 量程）实例：{len(over)} 处")

    if negate:
        # 阴性对照：把 factor 压到 1（不看真源增益）—— 若判据真有区分力，越界数应归零
        print()
        print("=== 阴性对照 --negate：factor 全部按 1 计算 ===")
        neg = 0
        for model, params in ranges.items():
            m = meta.get(model) or {}
            look = m.get("look") or LOOK_DEFAULT
            for it in look:
                pid = it.get("param")
                if not pid:
                    continue
                pr = params.get(pid)
                lo, hi = (float(pr["min"]), float(pr["max"])) if pr else (-1.0, 1.0)
                if 1.0 > hi or -1.0 < lo:
                    neg += 1
        print(f"阴性越界实例：{neg} 处  ⇒ {'判据有区分力（阳性 %d ≠ 阴性 %d）' % (len(over), neg) if neg != len(over) else '无区分力！'}")

    # 明细：只打越界最严重的 25 条
    print()
    print("明细（按比值降序，前 25）")
    for o in sorted(over, key=lambda x: -x["ratio"])[:25]:
        print(f"  {o['model']:24s} {o['param']:18s} factor={o['factor']:<4g} "
              f"moc3=[{o['moc3'][0]:.3f},{o['moc3'][1]:.3f}] want=[{o['want'][0]:.2f},{o['want'][1]:.2f}] "
              f"got=[{o['got'][0]:.3f},{o['got'][1]:.3f}] {o['ratio']:.2f}x")
    return 0


if __name__ == "__main__":
    sys.exit(main())

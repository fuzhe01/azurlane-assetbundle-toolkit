#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""motion3 曲线求值器 + 自检（只读）。

动机：`siren_motion3_vs_gallery_check.py` 第一版把 Bezier 段参数当成 4 个、
y 控制点当成固定在 v0/v1，导致采样全错、判据不可信。本模块按 Cubism
Motion3Json 官方语义重写，用**有解析解的人工样本**证明求值正确，再供比对脚本引用。

Cubism motion3 Segments 语义：
   前两个数是整条曲线起点 [time0, value0]；之后每段是 [type, ...data]，
   上一段末点即下一段起点（不重复写）。
     type 0 直线    : data=[targetTime, value]                        （2 个）
     type 1 贝塞尔  : data=[targetTime, cp1x, cp1y, cp2x, cp2y, value]（6 个）
     type 2 阶梯    : data=[targetTime, value]                        （t<target 保持 v0）
     type 3 逆阶梯  : data=[targetTime, value]                        （t<target 取 v1）
   Bezier 四个控制点 P0=(t0,v0) P1=(cp1x,cp1y) P2=(cp2x,cp2y) P3=(t1,v1)：
   x 单调，二分反解参数 s 使 x(s)=t；y(s) 即曲线值。

自检（--selftest）：直线 / 阶梯 / 逆阶梯 / 解析可解的对称贝塞尔 / 越界 / 真实文件无 NaN。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

# type -> type 之后紧跟的参数个数（不含 type 本身）
TYPE_STRIDE = {0: 2, 1: 6, 2: 2, 3: 2}


def _bezier(s: float, p0: float, p1: float, p2: float, p3: float) -> float:
    m = 1.0 - s
    return m * m * m * p0 + 3 * m * m * s * p1 + 3 * m * s * s * p2 + s * s * s * p3


def eval_segments(segs, t: float) -> float:
    n = len(segs)
    if n < 2:
        return float("nan")
    if t <= segs[0]:
        return float(segs[1])
    t0 = float(segs[0])
    v0 = float(segs[1])
    last_v = v0
    i = 2
    while i < n:
        typ = int(round(float(segs[i])))
        stride = TYPE_STRIDE.get(typ)
        if stride is None or i + 1 + stride > n:
            return last_v
        t1 = float(segs[i + 1])
        if typ == 0:  # 直线
            v1 = float(segs[i + 2])
            if t <= t1:
                if t1 <= t0:
                    return v1
                return v0 + (v1 - v0) * ((t - t0) / (t1 - t0))
            last_v = v1
        elif typ == 2:  # 阶梯：t<t1 保持 v0
            v1 = float(segs[i + 2])
            if t <= t1:
                return v0
            last_v = v1
        elif typ == 3:  # 逆阶梯：t<=t1 取 v1
            v1 = float(segs[i + 2])
            if t <= t1:
                return v1
            last_v = v1
        else:  # typ == 1 贝塞尔：t1, cp1x, cp1y, cp2x, cp2y, v1
            cp1x, cp1y = float(segs[i + 2]), float(segs[i + 3])
            cp2x, cp2y = float(segs[i + 4]), float(segs[i + 5])
            v1 = float(segs[i + 6])
            if t <= t1:
                if t1 <= t0:
                    return v1
                lo, hi = 0.0, 1.0
                for _ in range(60):
                    s = (lo + hi) * 0.5
                    if _bezier(s, t0, cp1x, cp2x, t1) < t:
                        lo = s
                    else:
                        hi = s
                s = (lo + hi) * 0.5
                return _bezier(s, v0, cp1y, cp2y, v1)
            last_v = v1
        t0, v0 = t1, v1
        i += 1 + stride
    return last_v


def sample(segs, t_end: float, steps: int = 240) -> list[float]:
    if not segs or len(segs) < 2:
        return []
    return [eval_segments(segs, t_end * k / steps) for k in range(steps + 1)]


def curve_end_time(segs) -> float:
    n = len(segs)
    if n < 2:
        return 0.0
    last_t = float(segs[0])
    i = 2
    while i < n:
        typ = int(round(float(segs[i])))
        stride = TYPE_STRIDE.get(typ, 2)
        if i + 1 + stride > n:
            break
        last_t = float(segs[i + 1])
        i += 1 + stride
    return last_t


def is_constant(segs, tol: float = 1e-9) -> tuple[bool, float]:
    if not segs or len(segs) < 2:
        return True, 0.0
    vals = [float(segs[1])]
    i = 2
    n = len(segs)
    while i < n:
        typ = int(round(float(segs[i])))
        stride = TYPE_STRIDE.get(typ, 2)
        if i + 1 + stride > n:
            break
        vals.append(float(segs[i + 1 + stride - 1]))
        i += 1 + stride
    spread = max(vals) - min(vals)
    return spread <= tol, spread


def _selftest() -> int:
    fails: list[str] = []

    def chk(name, cond, extra=""):
        if not cond:
            fails.append(f"{name} {extra}")
        print(("  ok   " if cond else "  FAIL ") + name + ("  " + extra if extra else ""))

    # ① 直线：两段 [0,0]->[1,10]->[2,5]
    lin = [0.0, 0.0, 0, 1.0, 10.0, 0, 2.0, 5.0]
    for t, want in ((0.0, 0.0), (0.25, 2.5), (0.5, 5.0), (0.75, 7.5), (1.0, 10.0), (1.5, 7.5)):
        got = eval_segments(lin, t)
        chk(f"直线 t={t}", abs(got - want) < 1e-9, f"got={got} want={want}")
    chk("直线越界 t=5", eval_segments(lin, 5.0) == 5.0)
    chk("直线越界 t=-1", eval_segments(lin, -1.0) == 0.0)

    # ② 阶梯 / 逆阶梯
    step = [0.0, 3.0, 2, 1.0, 7.0, 2, 2.0, 9.0]
    chk("阶梯 [0,1) 取 v0", eval_segments(step, 0.5) == 3.0)
    chk("阶梯 t=1 取 v0（<= 边界）", eval_segments(step, 1.0) == 3.0)
    chk("阶梯 (1,2] 取 v1=7", eval_segments(step, 1.5) == 7.0)
    inv = [0.0, 3.0, 3, 1.0, 7.0, 0, 2.0, 9.0]
    chk("逆阶梯 [0,1) 取 v1", eval_segments(inv, 0.5) == 7.0)

    # ③ 对称贝塞尔：P0=(0,0) P1=(2/3,0) P2=(4/3,8) P3=(2,8)
    #    x 参数化均匀 ⇒ s=t/2；y=8(3s²-2s³)
    bez = [0.0, 0.0, 1, 2.0, 2.0 / 3.0, 0.0, 4.0 / 3.0, 8.0, 8.0]
    for t in (0.5, 1.0, 1.5):
        s = t / 2.0
        want = 8.0 * (3 * s * s - 2 * s * s * s)
        got = eval_segments(bez, t)
        chk(f"对称贝塞尔 t={t}", abs(got - want) < 1e-6, f"got={got:.9f} want={want:.9f}")

    # ④ 退化贝塞尔（控制点在线段上）≈ 直线
    lin_bez = [0.0, 0.0, 1, 1.0, 1.0 / 3.0, 10.0 / 3.0, 2.0 / 3.0, 20.0 / 3.0, 10.0]
    worst = max(abs(eval_segments(lin_bez, k / 50) - 10.0 * k / 50) for k in range(51))
    chk("退化贝塞尔≈直线", worst < 1e-6, f"maxerr={worst:.3e}")

    # ⑤ 真实文件：全曲线采样不得产生 NaN
    here = Path(__file__).resolve().parents[2]
    probe = here / "third_party" / "siren" / "models" / "feiteliekaer" / "feiteliekaer_4" / "motions" / "idle.motion3.json"
    if probe.is_file():
        with probe.open("r", encoding="utf-8") as fh:
            m = json.load(fh)
        dur = float((m.get("Meta") or {}).get("Duration") or 30.0)
        nan = 0
        total = 0
        for c in m.get("Curves", []):
            total += 1
            if any(v != v for v in sample(c.get("Segments") or [], dur, 120)):
                nan += 1
        chk(f"真实文件采样无 NaN  {nan}/{total} 条", nan == 0)

    print("\n" + ("ALL PASS" if not fails else f"FAIL: {len(fails)} 项未通过\n   - " + "\n   - ".join(fails)))
    return 0 if not fails else 1


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(_selftest())
    print(__doc__)

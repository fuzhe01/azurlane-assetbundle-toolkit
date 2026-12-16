#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
motion3 段类型分布审计：证明两套阶梯判据各自覆盖了什么、漏没漏。

## 为什么有这个脚本（TROUBLESHOOTING §670 的遗留问题）

`scripts/extract_motions.py` 里有**两处**写 type=2 阶梯段的判据：

| 位置 | 判据 | 何时生效 |
|---|---|---|
| `extract_motions.py:462` | 段起点键三个浮点字段 (ins0, outs0, t3_0) 同时 ≈0（瞬切） | **最优先**，走不到后续分支 |
| `extract_motions.py:534` | 多项式 A·dt³ / B·dt² / C 三者皆 0（相对容差 `SEG_TOL`） | 只有 `:462` 没命中时才走 |

§670 尾部留的疑问是「`:534` 的判据为什么没命中」。
本轮（2026-12-16）实测结论：**它没漏**。`USE_LINEAR=True` 当年让所有段在 `:472`
提前 `continue`，根本走不到 `:534`——所以「没命中」是 `:472` 早退造成的假象，
配方 B（`USE_LINEAR=False`）已经绕开。

## 本脚本测什么

对产物 `Output/Live2D/<model>/motions/*.motion3.json` 做**只读**统计：

1. **段类型分布**：type=0 线性 / 1 贝塞尔 / 2 阶梯 各自多少段、覆盖多少模型。
2. **`:534` 判据的漏判检查**（本脚本的核心）：对每个 type=1 贝塞尔段，看它的
   两个控制点是否退化成「阶梯形态」——
   ```
   c1x ≈ t0 且 c2x ≈ t1          （时间轴控制点贴在段两端）
   且 |v1 - v0| > SPAN_EPS       （值确实有跳变）
   ```
   满足则说明这段曲线在段内几乎不动、只在段末瞬跳 ⇒ 本该是 type=2 却被写成
   type=1 ⇒ **`:534` 漏判**。实测 0 个。

   ⚠️ 反过来 `c1y ≈ v0 且 c2y ≈ v1 且 |v1-v0| ≈ 0` 是「整段定值」，那是
   `:541` 的 `type=0` 分支，也不算漏判——本脚本一并统计（也是 0）。

## 判据（退出码即结论）

- `exit 0`：漏判候选 = 0，两套判据覆盖完整。
- `exit 1`：发现漏判候选，打印样本（模型 / 参数 / v0 / v1）。

## 用法

```
py -3 scripts/diag/audit_motion_segtype.py              # 全库
py -3 scripts/diag/audit_motion_segtype.py --limit 300   # 只扫前 300 个文件（快）
py -3 scripts/diag/audit_motion_segtype.py --model feiteliekaer_4
```

## 踩坑记录

- 2026-12-16 第一版把 `Segments` 当成「每 3 个元素一段」解析，把时间值当成了
  段类型，输出了一堆 `type=178.83` 这种垃圾。真实格式是**扁平数组**：
  `[t0, v0, type, t1, v1, type, t2, v2, type, ...]`（首两元素是首点，之后每段
  先是一个 type 再是数据）。**type 决定本段长度：0/2/3 各 3 元素，1（贝塞尔）7 元素。**
"""
import argparse
import collections
import glob
import json
import os
import sys

# 与控制点「贴边」判定：比这更小的差值视为同一个数（float32 精度量级）
CONST_EPS = 1e-5
# 值跳变判定：比这更大的差值才算「真跳变」，否则是整段定值
SPAN_EPS = 1e-4

# Segments 里 type 决定本段占用多少个元素（含 type 本身）
_SEG_LEN = {0: 3, 2: 3, 3: 3, 1: 7}


def iter_segments(seg):
    """遍历扁平 Segments 数组，产出 (type, 起点索引)。

    格式：[t0, v0, type0, t1, v1, type1, t2, v2, ...]
    ⇒ 首两点是 [0],[1]，此后每个段的 type 在 i，数据跟在其后。
    """
    if len(seg) < 2:
        return
    i = 2
    while i < len(seg):
        t = seg[i]
        yield t, i
        step = _SEG_LEN.get(t, 3)
        i += step


def audit(paths, limit=0):
    counts = collections.Counter()
    models_with_step = collections.Counter()
    leak_step = []      # :534 漏判候选（贝塞尔实为阶梯）
    leak_const = []     # 贝塞尔实为整段定值
    bad = 0
    n_files = 0
    models = set()

    for f in paths:
        n_files += 1
        if limit and n_files > limit:
            break
        mk = os.path.basename(os.path.dirname(os.path.dirname(f)))
        models.add(mk)
        try:
            with open(f, encoding="utf-8") as fh:
                d = json.load(fh)
        except Exception:
            bad += 1
            continue
        for c in d.get("Curves") or []:
            seg = c.get("Segments") or []
            tgt = c.get("Target")
            for t, i in iter_segments(seg):
                counts[t] += 1
                if t == 2:
                    models_with_step[mk] += 1
                if t != 1 or i + 6 >= len(seg):
                    continue
                t0, v0 = seg[i - 2], seg[i - 1]
                t1, v1 = seg[i + 1], seg[i + 2]
                c1x, c1y, c2x, c2y = (seg[i + 3], seg[i + 4], seg[i + 5], seg[i + 6])
                span = abs(v1 - v0)
                flat_x = abs(c1x - t0) < CONST_EPS and abs(c2x - t1) < CONST_EPS
                if flat_x and span > SPAN_EPS:
                    leak_step.append((mk, tgt, v0, v1))
                elif (abs(c1y - v0) < CONST_EPS and abs(c2y - v1) < CONST_EPS
                      and span <= SPAN_EPS):
                    leak_const.append((mk, tgt, v0, v1))

    return {
        "files": n_files,
        "models": len(models),
        "counts": counts,
        "bad": bad,
        "models_with_step": models_with_step,
        "leak_step": leak_step,
        "leak_const": leak_const,
    }


def main():
    ap = argparse.ArgumentParser(description="motion3 段类型分布审计（TROUBLESHOOTING §670 遗留）")
    ap.add_argument("--root", default=os.path.join("Output", "Live2D"),
                    help="模型根目录（默认 Output/Live2D）")
    ap.add_argument("--model", help="只扫单个模型")
    ap.add_argument("--limit", type=int, default=0, help="只扫前 N 个文件（0=全部）")
    # ═══ 2026-12-16 阴性对照逼出来的第二条判据 ═══
    # 只查「贝塞尔控制点退化成阶梯」抓不到**丢失**形态：把 :462 判据改成 if False 后，
    # 那批瞬切段会退化成 type=0 线性「滑过」，控制点根本不存在，形态判据一律查不到
    # （实测：单模型 type=2 从 50081 掉到 5800，探针照样 PASS）。
    # ⇒ 必须同时卡「阶梯段占比下限」，否则判据无区分力。
    ap.add_argument("--min-step-ratio", type=float, default=0.0,
                    help="阶梯段占比下限（0=不检查）。做阴性对照/回归时给出实测基线值，"
                         "丢判据会让占比骤降从而变红。")
    args = ap.parse_args()

    if args.model:
        pat = os.path.join(args.root, args.model, "motions", "*.motion3.json")
    else:
        pat = os.path.join(args.root, "*", "motions", "*.motion3.json")
    paths = sorted(glob.glob(pat))
    if not paths:
        print("[ERROR] 没找到 motion3：%s" % pat)
        return 2

    r = audit(paths, args.limit)
    total = sum(r["counts"].values()) or 1
    print("扫描文件: %d   模型数: %d   解析失败: %d" % (r["files"], r["models"], r["bad"]))
    print("总段数: %d" % total)
    for k in sorted(r["counts"]):
        name = {0: "线性", 1: "贝塞尔", 2: "阶梯", 3: "反阶梯"}.get(k, "未知")
        v = r["counts"][k]
        print("  type=%s (%s): %d  (%.2f%%)" % (k, name, v, v * 100.0 / total))
    print("含阶梯段的模型: %d" % len(r["models_with_step"]))

    n_leak_step = len(r["leak_step"])
    n_leak_const = len(r["leak_const"])
    print()
    print("=== :534 判据漏判检查 ===")
    print("贝塞尔实为阶梯（漏判候选）: %d" % n_leak_step)
    print("贝塞尔实为整段定值        : %d" % n_leak_const)
    for s in r["leak_step"][:10]:
        print("   STEP?  model=%s target=%s v0=%r v1=%r" % s)
    for s in r["leak_const"][:5]:
        print("   CONST? model=%s target=%s v0=%r v1=%r" % s)

    if n_leak_step:
        print()
        print("[FAIL] 存在漏判候选：这些段本该是 type=2，被写成了 type=1")
        return 1

    # 第二条判据：阶梯段占比下限（抓「丢失」形态，形态判据抓不到）
    if args.min_step_ratio > 0:
        ratio = r["counts"].get(2, 0) * 1.0 / total
        print("阶梯段占比: %.2f%%  (下限 %.2f%%)" % (ratio * 100, args.min_step_ratio * 100))
        if ratio < args.min_step_ratio:
            print()
            print("[FAIL] 阶梯段占比跌破下限：判据可能失效（瞬切被写成线性滑过，"
                  "控制点不存在，形态判据查不到）")
            return 1

    print()
    print("[PASS] 无漏判：type=2 的分配覆盖了全部控制点退化成阶梯的段")
    return 0


if __name__ == "__main__":
    sys.exit(main())

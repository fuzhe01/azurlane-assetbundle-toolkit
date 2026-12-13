#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""apply_reimport_motions.py — 把重导产物合并进正式目录（零丢失）

## 为什么不用全量覆盖
全库重导有 6 个模型解不出个别 clip（effect / idle11 / idle1），
但**正式产物里这些 clip 有真实曲线**（如 wuqi_3:idle11 有 396 条）。
直接覆盖会丢掉它们 —— 违反「测据放宽当修复」原则。

## 合并规则
```
对每个模型 M、每个 clip C：
  临时有 C  → 用临时的（新配方：贝塞尔 + 阶梯）
  临时无 C  → 保留正式的（旧产物，不丢）
```
目录：临时用 motions/，正式已有 motions/ + motion/ 硬链接镜像。
换入时写 motions/<clip>，再回链 motion/（硬链接目标变了要重建）。

## 用法
  py -3 scripts/apply_reimport_motions.py --dry-run     # 看会覆盖/保留多少
  py -3 scripts/apply_reimport_motions.py --apply       # 真换入
"""
import argparse
import io
import os
import shutil
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP = os.environ.get('L2D_REIMPORT_DIR') or os.path.join(R, '.diag', 'reimport_all2')
PROD = os.path.join(R, 'Output', 'Live2D')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--apply', action='store_true')
    args = ap.parse_args()

    tmps = sorted(m for m in os.listdir(TMP) if os.path.isdir(os.path.join(TMP, m)))
    n_new = n_keep = n_skip_model = 0
    plan = []

    for m in tmps:
        td = os.path.join(TMP, m, 'motions')
        pd = os.path.join(PROD, m, 'motions')
        if not os.path.isdir(td):
            n_skip_model += 1
            continue
        tclips = {f for f in os.listdir(td) if f.endswith('.motion3.json')}
        pclips = ({f for f in os.listdir(pd) if f.endswith('.motion3.json')}
                  if os.path.isdir(pd) else set())
        new = tclips & (tclips | pclips)   # 临时有的全部换入
        keep = pclips - tclips             # 正式有、临时无 → 保留
        n_new += len(new)
        n_keep += len(keep)
        if keep:
            plan.append((m, len(new), sorted(keep)[:4]))

    print('=== 合并计划 ===')
    print('  临时模型:', len(tmps))
    print('  换入新配方 clip:', n_new)
    print('  保留旧 clip（临时无）:', n_keep)
    print('  跳过无 motions/ 模型:', n_skip_model)
    print()
    print('=== 保留明细（有 clip 被保住的模型）===')
    for m, n, clips in plan:
        print('  %-18s 换入%-4d 保留 %s' % (m, n, ', '.join(clips)))

    if not args.apply:
        print('\n（--dry-run：未写盘）')
        return 0

    # 真换入
    print('\n=== 写盘 ===')
    done = 0
    for m in tmps:
        td = os.path.join(TMP, m, 'motions')
        pd = os.path.join(PROD, m, 'motions')
        if not os.path.isdir(td):
            continue
        os.makedirs(pd, exist_ok=True)
        for f in os.listdir(td):
            sp = os.path.join(td, f)
            if not os.path.isfile(sp):
                continue
            dp = os.path.join(pd, f)
            # 若目标已存在（硬链接），先断链再复制，避免改到镜像/旧产物
            if os.path.exists(dp):
                os.unlink(dp)
            shutil.copy2(sp, dp)
            done += 1
        # 🔴 2026-12-13 修：原实现只在 `not os.path.exists(dp)` 时建链，
        #   但前面 unlink 后 copy 已让 motions/ 与 motion/ 断链 ⇒ 老脚本读到旧内容。
        #   判据：264 个模型 motion/ 与 motions/ 的 inode 必须一致。
        legacy = os.path.join(PROD, m, "motion")
        os.makedirs(legacy, exist_ok=True)
        for f in os.listdir(pd):
            sp, dp = os.path.join(pd, f), os.path.join(legacy, f)
            if not os.path.isfile(sp):
                continue
            if os.path.exists(dp):
                if os.stat(sp).st_ino == os.stat(dp).st_ino:
                    continue                  # 已是硬链
                os.unlink(dp)                 # 断旧链/旧内容
            try:
                os.link(sp, dp)
            except OSError:
                shutil.copy2(sp, dp)

    print('  写入 clip:', done)
    print('完成。')
    return 0


if __name__ == '__main__':
    sys.exit(main())

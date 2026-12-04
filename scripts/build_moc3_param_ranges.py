#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成全库 moc3 参数量程表：{model: {pid: {min, max, default}}}。

## 为什么需要
SIREN 的 state/carry 分类依赖 `defaultSwitchLike(rng)` —— 判断 moc 默认值是否贴 0/±1。
`rng` 就是本表。没有它，所有参数都会被当成"默认值贴 0/1"（该函数的缺失分支返回 True），
导致连续摆位参数（All_X 默认 0）被误判成开关。

## 数据源
`moc3` 包（0.1.0）的 section API：
    parameter.ids            str64 × N
    parameter.max_values     f32  × N
    parameter.min_values     f32  × N
    parameter.default_values f32  × N

## 产物
Output/gallery_v2/moc3_param_ranges.json

## 用法
    py -3 scripts/build_moc3_param_ranges.py
    py -3 scripts/build_moc3_param_ranges.py --models feiteliekaer_4
"""
import argparse
import glob
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from paths import LIVE2D_OUT, GALLERY_OUT  # noqa: E402

OUT = os.path.join(GALLERY_OUT, 'moc3_param_ranges.json')


def read_ranges(moc_path):
    import moc3
    m = moc3.Moc3.from_file(moc_path)
    ids = list(m.get('parameter.ids'))
    maxs = list(m.get('parameter.max_values'))
    mins = list(m.get('parameter.min_values'))
    defs = list(m.get('parameter.default_values'))
    n = len(ids)
    if not (len(maxs) == len(mins) == len(defs) == n):
        return None, '长度不一致 ids=%d max=%d min=%d def=%d' % (
            n, len(maxs), len(mins), len(defs))
    out = {}
    for i in range(n):
        lo, hi, dv = float(mins[i]), float(maxs[i]), float(defs[i])
        # 校验 min <= default <= max（SIREN moc3.js 同判据）
        if not (lo - 1e-6 <= dv <= hi + 1e-6):
            return None, '第 %d 项越界 min=%s def=%s max=%s' % (i, lo, dv, hi)
        out[ids[i]] = {'min': round(lo, 4), 'max': round(hi, 4), 'default': round(dv, 4)}
    return out, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--models', help='逗号分隔模型名；省略则全库')
    args = ap.parse_args()

    if args.models:
        models = [x.strip() for x in args.models.split(',') if x.strip()]
    else:
        models = sorted(d for d in os.listdir(LIVE2D_OUT)
                        if os.path.isdir(os.path.join(LIVE2D_OUT, d)))

    result = {}
    bad = []
    for i, m in enumerate(models, 1):
        cands = glob.glob(os.path.join(LIVE2D_OUT, m, '*.moc3'))
        if not cands:
            bad.append((m, '无 moc3'))
            continue
        try:
            r, err = read_ranges(cands[0])
        except Exception as e:
            bad.append((m, 'EXC: ' + str(e)[:60]))
            continue
        if r is None:
            bad.append((m, err))
            continue
        result[m] = r
        if i % 20 == 0 or i == len(models):
            print('  ... %d/%d' % (i, len(models)))

    print()
    print('成功 %d / 失败 %d' % (len(result), len(bad)))
    for m, why in bad[:8]:
        print('  [失败] %-24s %s' % (m, why))

    if result:
        # 合并写（保留已有）
        old = {}
        if os.path.exists(OUT):
            try:
                old = json.load(io.open(OUT, encoding='utf-8'))
            except Exception:
                old = {}
        old.update(result)
        io.open(OUT, 'w', encoding='utf-8', newline='\n').write(
            json.dumps(old, ensure_ascii=False, separators=(',', ':')))
        print()
        print('已写: %s（累计 %d 个模型，%.1f MB）'
              % (OUT, len(old), os.path.getsize(OUT) / 1024 / 1024))


if __name__ == '__main__':
    main()

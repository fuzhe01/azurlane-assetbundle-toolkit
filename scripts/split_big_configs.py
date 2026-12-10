#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""split_big_configs.py — 把大配置按模型拆分 + 生成索引。

## 为什么需要（2026-12-09）

画廊运行时 fetch 的配置里有 4 个特别大：
```
curve_nature.json         62.5 MB   { note, models: {<model>: ...} }
motion_curve_sets.json    36.2 MB   { <model>: ... }
param_drawables.json       6.3 MB   { <model>: ... }
moc3_param_ranges.json     5.7 MB   { <model>: ... }
                          合计 ~111 MB
```

问题：
```
① 首屏加载慢（解析 62MB JSON 要几秒）
② 每次重建都写 100MB
③ 换一个模型也要重新下载全部
```

## 拆分方案

```
原：curve_nature.json  (62.5 MB)
新：curve_nature/_index.json       [{model...}]  +  {note, split:true, count:N}
    curve_nature/<model>.json      { ...单模型的内容... }

画廊加载逻辑改成：
  ① fetch _index.json（很小）
  ② 按需 fetch <model>.json
  ③ 失败时回退 fetch 原整文件（向后兼容）
```

## 用法

    py -3 scripts/split_big_configs.py --plan       # 只看会拆什么
    py -3 scripts/split_big_configs.py --apply      # 真拆

## 退出码
    0 = 成功
    1 = 有失败
"""
import argparse
import io
import json
import os
import shutil
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
GALLERY = os.path.join(ROOT, 'Output', 'gallery_v2')

# 要拆的配置：(文件名, 是否两层 {note, models})
TARGETS = [
    ('curve_nature.json', True),           # { note, models: {...} }
    ('motion_curve_sets.json', False),     # { <model>: ... }
    ('param_drawables.json', False),       # { <model>: ... }
    ('moc3_param_ranges.json', False),     # { <model>: ... }
    # 🔴 2026-12-10：clip_state_carry 全量生成后 4.44 → 64.8 MB
    #   前端 index.html:4934 原本整文件 fetch，切模型要下 64.8 MB
    #   结构是 {version, idle_re, models:{...}} ⇒ two_layer=True
    #   meta（version/idle_re）会进 _index.json，models 拆分
    ('motion_chain.json', True),
]

# 拆出的阈值：小于这个不进子目录（避免碎文件）
MIN_SIZE_MB = 1.0


def split_one(name, two_layer, apply):
    src = os.path.join(GALLERY, name)
    if not os.path.isfile(src):
        return {'name': name, 'status': 'MISSING'}

    sz_mb = os.path.getsize(src) / 1048576
    if sz_mb < MIN_SIZE_MB:
        return {'name': name, 'status': 'SKIP_SMALL', 'mb': round(sz_mb, 1)}

    d = json.load(io.open(src, encoding='utf-8'))
    if not isinstance(d, dict):
        return {'name': name, 'status': 'NOT_DICT'}

    # 取模型表
    if two_layer:
        models = d.get('models')
        if not isinstance(models, dict):
            return {'name': name, 'status': 'NO_MODELS_KEY'}
        meta = {k: v for k, v in d.items() if k != 'models'}
    else:
        models = d
        meta = {}

    if not models:
        return {'name': name, 'status': 'EMPTY_MODELS'}

    stem = name[:-5]                     # 去掉 .json
    outdir = os.path.join(GALLERY, stem)

    info = {
        'name': name,
        'status': 'PLAN' if not apply else 'OK',
        'mb': round(sz_mb, 1),
        'models': len(models),
        'outdir': stem,
    }

    if not apply:
        return info

    # ── 真拆
    if os.path.isdir(outdir):
        shutil.rmtree(outdir)
    os.makedirs(outdir, exist_ok=True)

    written = 0
    total_bytes = 0
    for m, v in models.items():
        # 文件名安全化（模型名都是 [a-z0-9_]）
        safe = ''.join(c for c in str(m) if c.isalnum() or c in '_-')
        if not safe:
            continue
        p = os.path.join(outdir, safe + '.json')
        txt = json.dumps(v, ensure_ascii=False, separators=(',', ':'))
        io.open(p, 'w', encoding='utf-8', newline='\n').write(txt)
        written += 1
        total_bytes += len(txt.encode('utf-8'))

    # index：{meta..., split:true, models:[名字...]}
    idx = dict(meta)
    idx['split'] = True
    idx['source'] = name
    idx['count'] = written
    idx['models'] = sorted(str(m) for m in models.keys())
    io.open(os.path.join(outdir, '_index.json'), 'w',
            encoding='utf-8', newline='\n').write(
        json.dumps(idx, ensure_ascii=False, separators=(',', ':')))

    # 原文件保留（向后兼容），但改名加 .full 后缀？
    # ⚠️ 不。保留原名，画廊先试 _index 再回退原文件。
    #    但加一个标记文件说明"已拆分"
    info['written'] = written
    info['dir_mb'] = round(total_bytes / 1048576, 1)
    return info


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--plan', action='store_true')
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args()

    if not (a.plan or a.apply):
        a.plan = True

    print('=' * 74)
    print('大配置按模型拆分 — scripts/split_big_configs.py')
    print('=' * 74)

    results = []
    for name, two_layer in TARGETS:
        r = split_one(name, two_layer, a.apply)
        results.append(r)
        st = r['status']
        if st == 'MISSING':
            print('  %-26s ❌ 文件不存在' % name)
        elif st == 'SKIP_SMALL':
            print('  %-26s ⏭  跳过（%.1f MB < %.1f MB）' % (name, r['mb'], MIN_SIZE_MB))
        elif st in ('NOT_DICT', 'NO_MODELS_KEY', 'EMPTY_MODELS'):
            print('  %-26s ❌ 结构不符（%s）' % (name, st))
        elif st in ('PLAN', 'OK'):
            print('  %-26s %5.1f MB  %4d 模型 → %s/'
                  % (name, r['mb'], r['models'], r['outdir']))
            if st == 'OK':
                print('  %-26s       写出 %d 个文件，共 %.1f MB'
                      % ('', r['written'], r['dir_mb']))

    ok = [r for r in results if r['status'] in ('PLAN', 'OK', 'SKIP_SMALL')]
    bad = [r for r in results if r['status'] not in ('PLAN', 'OK', 'SKIP_SMALL')]

    print()
    print('=' * 74)
    print('%d/%d 可拆；%d 个有结构问题' % (len(ok), len(results), len(bad)))
    if not a.apply:
        print('（--plan 模式，未写盘。真拆请加 --apply）')
    else:
        print('⚠️ 画廊端需要配套改加载逻辑（先试 _index，失败回退整文件）')
    print('=' * 74)
    return 0 if not bad else 1


if __name__ == '__main__':
    sys.exit(main())
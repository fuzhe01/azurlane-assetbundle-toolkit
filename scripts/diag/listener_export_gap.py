#!/usr/bin/env python3
"""查 listener_data → state_sets 导出为什么 59 条只剩 3 条。

## 已知
```
源表 listener_data 非空   60
满足导出条件（change 非空 + parameter 有效）  59
导出产物 state_sets 非空  3     ← 差 56 条！
```

## 候选原因
| # | 原因 |
|---|---|
| A | `change` 条目格式不符（`len(entry) >= 3` 不满足）|
| B | `kind` 不是 action 类，被别的分支吞掉 |
| C | 导出后又被 `extra` 覆盖 |
| D | 前端读的不是 `state_sets`（读 `react`？）|
"""
import collections
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'


def main():
    src = json.load(open(os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json'),
                         encoding='utf-8'))
    rows = [v for v in src.values() if isinstance(v, dict)]

    print('=' * 92)
    print('① 源表 listener_data 的 change 条目格式')
    print('=' * 92)
    ok = 0
    bad = []
    for r in rows:
        ld = r.get('listener_data')
        if not isinstance(ld, dict) or not ld.get('change'):
            continue
        p = r.get('parameter')
        if not p or p == 'empty':
            continue
        ch = ld['change']
        allok = all(isinstance(e, list) and len(e) >= 3 for e in ch)
        if allok:
            ok += 1
        else:
            bad.append((r.get('id'), p, ch))
    print(f'  change 全部条目 len>=3 的行: {ok}')
    print(f'  有不符条目的行: {len(bad)}')
    for b in bad[:3]:
        print(f'    id={b[0]} param={b[1]!r} change={json.dumps(b[2], ensure_ascii=False)[:180]}')

    print()
    print('=' * 92)
    print('② 这些行最终被分类成什么 kind')
    print('=' * 92)
    exp = json.load(open(os.path.join(ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json'),
                         encoding='utf-8'))
    c = collections.Counter()
    n_in_map = 0
    for mk, rs in exp.items():
        for r in rs or []:
            if isinstance(r, dict):
                c[r.get('kind')] += 1
                if r.get('state_sets'):
                    n_in_map += 1
    print(f'  导出条目 kind 分布: {dict(c)}')
    print(f'  含 state_sets 的条目: {n_in_map}')

    print()
    print('=' * 92)
    print('③ 前端到底读哪个字段')
    print('=' * 92)
    html = open(os.path.join(ROOT, 'gallery_src', 'index.html'), encoding='utf-8').read()
    for kw in ('state_sets', 'stateSets', 'listener_data', 'listen_data'):
        n = html.count(kw)
        print(f'  {kw}: {n} 次')

    print()
    print('=' * 92)
    print('【结论】')
    print('=' * 92)
    print(f'''  源表可导出的 {ok} 条，导出产物只有 {n_in_map} 条 state_sets。
  ⇒ 缺口 {ok - n_in_map} 条，需要查 build_ship_l2d_map.py 的落盘路径
     （可能 `extra['state_sets']` 被后续分支覆盖，或该行的 kind 走了别的 return）
''')


if __name__ == '__main__':
    sys.exit(main())

#!/usr/bin/env python3
"""查 start_value 真源分布 + 导出缺口。"""
import collections
import json
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'

src = json.load(open(ROOT + r'\inputs\azdata\ship_l2d.json', encoding='utf-8'))
rows = [v for v in src.values() if isinstance(v, dict)]

print('=' * 88)
print('① 真源 start_value 分布')
print('=' * 88)
c = collections.Counter(r.get('start_value') for r in rows)
print(f'  条目 {len(rows)}')
for v, n in c.most_common(12):
    print(f'    start_value={v!s:<10} {n:>5} 条')

nz = [r for r in rows if r.get('start_value') not in (0,)]
print(f'\n  非零 start_value: {len(nz)} 条')
for r in nz[:8]:
    print(f'    id={r.get("id")!s:<10} start_value={r.get("start_value")!s:<8} '
          f'mode={r.get("mode")} param={r.get("parameter")!r}')

# 非零 start_value 与 mode 的交叉
print(f'\n  非零 start_value 的 mode 分布: '
      f'{dict(collections.Counter(r.get("mode") for r in nz))}')

print()
print('=' * 88)
print('② 导出 map 的缺口')
print('=' * 88)
exp = json.load(open(ROOT + r'\Output\gallery_v2\ship_l2d_map.json', encoding='utf-8'))
tot = n = 0
for mk, rs in exp.items():
    for r in rs or []:
        if isinstance(r, dict):
            tot += 1
            if 'start_value' in r:
                n += 1
print(f'  导出条目 {tot}，含 start_value 的 {n}')
print(f'  ⇒ 缺口 {tot - n} 条')

# 有 start_value 的那 4 条长什么样
print(f'\n  已导出的 4 条样例:')
k = 0
for mk, rs in exp.items():
    for r in rs or []:
        if isinstance(r, dict) and 'start_value' in r:
            print(f'    {mk}: {json.dumps({kk: r[kk] for kk in ("draw","param","mode","start_value") if kk in r}, ensure_ascii=False)}')
            k += 1
            if k >= 4:
                break
    if k >= 4:
        break

print()
print('=' * 88)
print('③ 结论')
print('=' * 88)
print(f'''
  真源 `start_value` 2505/2505 全有值，但**只有 {len(nz)} 条非零**。
  ⇒ 绝大多数是 0 ⇒ 即便漏了，影响也有限。
  ⇒ 但那 {len(nz)} 条非零的，正是「参数初值不为 0」的参数——
     它们的 `Additive` 初始化结果不同 ⇒ **可能正是「输入参数不同 ⇒ 动画有差异」的来源之一**。

  导出缺口：{tot - n} 条没带 start_value。
  ⇒ 要接「初始化 Additive」，先让 build_ship_l2d_map.py 把这个字段导出来。
''')

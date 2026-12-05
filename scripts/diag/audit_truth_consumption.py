"""盘点「配置有、我们没消费」的真源字段与数据文件。

## 治什么
本轮已发现三个「数据在盘上、前端没加载」+ 一个「真源字段语义没实现」
（range_abs / mode=1 / moc3 量程）。说明**缺的不是某个具体机制，而是一张盘点表**。

## 判据（两层）
① 真源字段层：ship_l2d_map.json 里出现过的所有字段 vs index.html 里消费过的
② 数据文件层：Output/gallery_v2/*.json 在盘上 vs 前端 fetch 过
两层都跑，输出「有数据但从没被读」的清单。
"""
import io
import json
import os
import re

ROOT = r'D:\azurlane-assetbundle-toolkit'
IDX = os.path.join(ROOT, 'gallery_src', 'index.html')
MAP = os.path.join(ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json')
GV = os.path.join(ROOT, 'Output', 'gallery_v2')

src = io.open(IDX, encoding='utf-8').read()
# 剥注释：注释里出现的字段名不算消费
code = re.sub(r'/\*.*?\*/', '', src, flags=re.S)
code = re.sub(r'^\s*//.*$', '', code, flags=re.M)

print('=' * 70)
print('① 真源字段层：ship_l2d_map.json 的字段 vs 前端消费')
print('=' * 70)
data = json.load(open(MAP, encoding='utf-8'))
field_cnt = {}
for model, rows in data.items():
    for r in rows or []:
        if not isinstance(r, dict):
            continue
        for k in r:
            field_cnt[k] = field_cnt.get(k, 0) + 1

used, unused = [], []
for f, n in sorted(field_cnt.items(), key=lambda x: -x[1]):
    # 前端里出现该字段名的几种写法
    pats = [r'\.%s\b' % re.escape(f), r"['\"]%s['\"]" % re.escape(f),
            r'\b%s\s*[:=]' % re.escape(f)]
    hit = any(re.search(p, code) for p in pats)
    (used if hit else unused).append((f, n))

print('  字段总数: %d   前端消费: %d   未消费: %d' %
      (len(field_cnt), len(used), len(unused)))
print()
print('  ── 未消费字段（有数据但前端从不读）──')
for f, n in unused:
    print('    %-24s %6d 行' % (f, n))

print()
print('=' * 70)
print('② 数据文件层：盘上 JSON vs 前端 fetch')
print('=' * 70)
fetched = set(re.findall(r'fetch\(\s*[\'"]([^\'"]+)[\'"]', src))
fetched_norm = set(x.split('?')[0].lstrip('./') for x in fetched)
print('  前端 fetch 的 URL (%d):' % len(fetched))
for x in sorted(fetched):
    print('    %s' % x)
print()
print('  ── 盘上有、前端没 fetch 的 JSON ──')
orphans = []
for fn in sorted(os.listdir(GV)):
    if not fn.endswith('.json'):
        continue
    if fn in ('_costume_params.old.json',):
        continue
    if fn in fetched_norm or ('gallery_v2/' + fn) in fetched_norm:
        continue
    sz = os.path.getsize(os.path.join(GV, fn))
    orphans.append((fn, sz))
for fn, sz in orphans:
    print('    %-34s %8.1f KB' % (fn, sz / 1024))
print()
print('  共 %d 个未被前端读取' % len(orphans))

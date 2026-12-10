"""只读扫：哪些模型有 type14 数据（D33 stopDrag 阳性判据的前提）。

## 背景
verify_stopdrag.py 默认 zhenzhuhao_2 type14=0 ⇒ 无法做阳性注入。
真源 live2ddrag.lua:256 的 stopDrag 语义：拖动中播动作 ⇒ 清空 dragDown。
需要找一个同时有「拖动行」和「type14 动作行」的模型。
"""
import json
import io
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'

# 候选数据文件
cands = []
for base, dirs, files in os.walk(os.path.join(ROOT, 'Output', 'gallery_v2')):
    for fn in files:
        if fn in ('ship_l2d.json', 'index.json', 'motion_chain.json',
                  'l2d_behavior.json'):
            cands.append(os.path.join(base, fn))

print('候选数据文件:', len(cands))
for p in cands[:10]:
    print('  ', os.path.relpath(p, ROOT), os.path.getsize(p))

# 从 verify_stopdrag.py 看它读的是哪个字段
p = os.path.join(ROOT, 'scripts', 'diag', 'verify_stopdrag.py')
s = io.open(p, encoding='utf-8', errors='replace').read() if os.path.isfile(p) else ''
print()
print('=== verify_stopdrag.py 的数据读取逻辑 ===')
for i, l in enumerate(s.split('\n'), 1):
    if 'type14' in l or 'relation' in l.lower() or 'rows' in l:
        print('  L%-4d %s' % (i, l.strip()[:105]))
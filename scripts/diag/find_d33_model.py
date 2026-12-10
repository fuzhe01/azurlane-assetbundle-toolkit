"""只读：从 ship_l2d_map.json 找有 kind:drag 的模型 key（D33 阳性候选）。"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
p = r'D:\azurlane-assetbundle-toolkit\Output\gallery_v2\ship_l2d_map.json'
data = json.load(io.open(p, encoding='utf-8'))
print('顶层类型:', type(data).__name__)
if isinstance(data, dict):
    print('顶层键数:', len(data))
    keys = list(data.keys())[:5]
    print('样例键:', keys)

found = []
def walk(o, path, depth=0):
    if depth > 3:
        return
    if isinstance(o, dict):
        if o.get('kind') == 'drag':
            found.append((path, o.get('draw'), o.get('param')))
        for k, v in o.items():
            if isinstance(v, (dict, list)):
                walk(v, path + '/' + str(k), depth + 1)
    elif isinstance(o, list):
        for i, v in enumerate(o):
            if isinstance(v, (dict, list)):
                walk(v, path + '/[%d]' % i, depth + 1)

walk(data, '')
print()
print('含 kind:drag 的行数:', len(found))
for path, draw, param in found[:15]:
    # 提取模型 key（路径第一段/第二段）
    print('  %-60s draw=%-14s param=%s' % (path[:60], draw, param))

# 按顶层 key 统计
from collections import Counter
models = Counter()
for path, _, _ in found:
    parts = path.strip('/').split('/')
    # 找 ship key：通常是二级键
    key = parts[1] if len(parts) > 1 else parts[0] if parts else '?'
    models[key] += 1
print()
print('按模型统计（前 10）:')
for k, n in models.most_common(10):
    print('  %-24s %d 行 drag' % (k, n))
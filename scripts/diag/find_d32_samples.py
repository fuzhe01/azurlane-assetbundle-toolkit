"""找有 action_list（多动作）的模型和 draw，供 D32 验证用。"""
import io
import json
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
MAP = ROOT + r'\Output\gallery_v2\ship_l2d_map.json'

d = json.load(io.open(MAP, encoding='utf-8'))
print('=== 找 action_list 长度 > 1 的行 ===')
hits = []
for k, rows in d.items():
    if not isinstance(rows, list):
        continue
    for r in rows:
        al = r.get('action_list')
        if isinstance(al, list) and len(al) > 1:
            hits.append((k, r.get('draw'), len(al), al[:3]))
print('命中 %d 行' % len(hits))
for h in hits[:10]:
    print('  %-22s draw=%-16s n=%d  %s' % (h[0], h[1], h[2], str(h[3])[:50]))

print()
print('=== 按模型聚合 ===')
by = {}
for k, dr, n, al in hits:
    by.setdefault(k, []).append((dr, n))
ranked = sorted(by.items(), key=lambda x: -len(x[1]))
for k, v in ranked[:8]:
    print('  %-22s %d 行  例: %s' % (k, len(v), v[0]))

print()
if ranked:
    print('推荐模型: %s   推荐 draw: %s' % (ranked[0][0], ranked[0][1][0][0]))
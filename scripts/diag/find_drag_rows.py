"""只读：找 __l2Rows 的数据源与有 drag 行的模型。"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'

print('=== __l2Rows 定义与数据源 ===')
idx = io.open(os.path.join(ROOT, 'gallery_src', 'index.html'),
              encoding='utf-8', errors='replace').read()
lines = idx.split('\n')
for i, l in enumerate(lines, 1):
    if '__l2Rows' in l and ('=' in l or 'function' in l):
        print('  L%-6d %s' % (i, l.strip()[:110]))

print()
print('=== 找行表数据文件（含 kind:drag）===')
root = os.path.join(ROOT, 'Output', 'gallery_v2')
hits = []
for base, dirs, files in os.walk(root):
    for fn in files:
        if not fn.endswith('.json'):
            continue
        p = os.path.join(base, fn)
        try:
            sz = os.path.getsize(p)
            if sz > 8 * 1024 * 1024:
                continue
            s = io.open(p, encoding='utf-8', errors='replace').read()
        except Exception:
            continue
        if re.search(r'"kind"\s*:\s*"drag"|"kind"\s*:\s*\'drag\'', s):
            n = len(re.findall(r'"kind"\s*:\s*"drag"', s))
            hits.append((os.path.relpath(p, ROOT), n))
print('  含 kind:drag 的文件数:', len(hits))
for p, n in hits[:12]:
    print('   ', p, '→', n, '行')
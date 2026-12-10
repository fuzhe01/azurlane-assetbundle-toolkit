"""只读：确认 D33 真实 pointer 阳性判据的可行性。

## 需要确认三件事
① __l2StopDragApplied 出口是否真实可读（不是闭包）
② __l2DragState() 是否能反映 dragging 状态变化
③ 哪些模型的行表有 kind==='drag' + param（能建立 dragDown）

不启动浏览器，只扫源码 + 数据。
"""
import io
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'

print('=== ① __l2StopDragApplied 出口 ===')
idx = io.open(os.path.join(ROOT, 'gallery_src', 'index.html'),
              encoding='utf-8', errors='replace').read()
for i, l in enumerate(idx.split('\n'), 1):
    if '__l2StopDragApplied' in l:
        print('  L%-6d %s' % (i, l.strip()[:110]))

print()
print('=== ② __l2DragState 出口 ===')
for i, l in enumerate(idx.split('\n'), 1):
    if '__l2DragState' in l and 'window.' in l:
        print('  L%-6d %s' % (i, l.strip()[:110]))

print()
print('=== ③ 行表里 kind==drag 的模型（从 index.json / motion_chain 扫）===')
p = os.path.join(ROOT, 'Output', 'gallery_v2', 'index.json')
if os.path.isfile(p):
    try:
        data = json.load(io.open(p, encoding='utf-8'))
    except Exception as e:
        print('  读取失败:', str(e)[:100])
        data = None
    if data:
        print('  顶层键:', list(data.keys())[:8] if isinstance(data, dict) else type(data))
        # 找含 drag 的 skin 条目
        n = 0
        if isinstance(data, dict):
            for k, v in data.items():
                s = json.dumps(v, ensure_ascii=False) if not isinstance(v, str) else v
                if 'drag' in s.lower() and n < 8:
                    print('  ', k, '→ 含 drag')
                    n += 1
            print('  含 drag 的条目数(前8):', n)
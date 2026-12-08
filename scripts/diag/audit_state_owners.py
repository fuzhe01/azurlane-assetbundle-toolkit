"""量化「状态属主分裂」：页面里有多少处在写 TV/符纸状态参数。

## 目的
全局根因报告说「20 处各自 setParameterValueById、两套豁免不通」。
本脚本精确统计写 touch_drag26/27、Param163/162/164 的位置，作为 A 方案的改动清单。
"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
TARGETS = ('touch_drag26', 'touch_drag27', 'Param163', 'Param162', 'Param164',
           'touch_drag23', 'touch_drag24')

files = [os.path.join(ROOT, 'gallery_src', 'index.html')]
for root, dirs, fs in os.walk(os.path.join(ROOT, 'gallery_src')):
    for f in fs:
        if f.endswith('.js'):
            files.append(os.path.join(root, f))

for f in files:
    lines = io.open(f, encoding='utf-8', errors='replace').read().split('\n')
    hits = {}
    for i, ln in enumerate(lines, 1):
        for t in TARGETS:
            if t in ln:
                # 判断是否写操作
                is_write = any(k in ln for k in (
                    'setParameterValueBy', '_parameterValues[', 'setTargetValue',
                    'targetValueSet', 'setParam', '.value=', '=v', '= value'))
                hits.setdefault(t, []).append((i, is_write, ln.strip()[:100]))
    if not hits:
        continue
    print(f'\n=== {os.path.relpath(f, ROOT)} ===')
    for t in TARGETS:
        arr = hits.get(t) or []
        writes = [a for a in arr if a[1]]
        print(f'  {t:16s} 出现 {len(arr):3d} 处，其中写 {len(writes):3d} 处')
        for i, w, txt in writes[:4]:
            print(f'      L{i}: {"W" if w else "R"} {txt[:90]}')

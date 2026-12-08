"""检查页面里所有重复的 id（HTML 规范要求 id 唯一）。"""
import io
import re
import sys
from collections import Counter

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'
src = io.open(P, encoding='utf-8').read()
lines = src.split('\n')

# 只扫 HTML 标签区（排除 <script> 与 <style> 里的字符串）
# 简化：找 id="xxx" 出现在 < 之后的标签里
ids = []
in_script = False
in_style = False
for i, ln in enumerate(lines, 1):
    low = ln.lower()
    if '<script' in low:
        in_script = True
    if '</script>' in low:
        in_script = False
    if '<style' in low:
        in_style = True
    if '</style>' in low:
        in_style = False
    if in_script or in_style:
        continue
    for m in re.finditer(r'\bid\s*=\s*"([^"]+)"', ln):
        ids.append((m.group(1), i))

c = Counter(x for x, _ in ids)
dup = {k: v for k, v in c.items() if v > 1}
print(f'HTML 区里 id 总数: {len(ids)}  唯一: {len(c)}')
print()
if dup:
    print(f'❌ 重复的 id: {len(dup)} 个')
    for k, v in sorted(dup.items(), key=lambda x: -x[1]):
        locs = [str(i) for x, i in ids if x == k]
        print(f'  {k:24s} × {v}  行 {", ".join(locs[:8])}')
else:
    print('✅ 无重复 id')
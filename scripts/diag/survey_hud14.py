"""盘点 HUD 12 组的实际构成。"""
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'

s = io.open(ROOT + r'\gallery_src\l2d_hud_data.js',
            encoding='utf-8', errors='replace').read()

print('=== ① l2d_hud_data.js 的 collect 返回字段 ===')
i = s.find('return {')
if i < 0:
    i = s.find('collect')
seg = s[i:i + 2500]
for m in re.finditer(r'^\s{2,10}([a-zA-Z_][\w]*)\s*:\s*([^,\n]+)', seg, re.M):
    k, v = m.group(1), m.group(2).strip()
    if k in ('return',):
        continue
    print('  %-14s : %s' % (k, v[:56]))

print()
print('=== ② l2d_hud_panel.js 的 section 标题 ===')
p = io.open(ROOT + r'\gallery_src\l2d_hud_panel.js',
            encoding='utf-8', errors='replace').read()
# 找 sec('xxx', ...) 或 addSection('xxx', ...) 这类
pats = [
    r"sec\('([^']{2,24})'",
    r"\('([^']{2,24})',\s*\(\)\s*=>",
    r'sec\("([^"]{2,24})"',
]
found = set()
for pat in pats:
    for m in re.finditer(pat, p):
        found.add(m.group(1))
if found:
    for x in sorted(found):
        print('  -', x)
else:
    # 退一步：找所有 SEC 常量
    for m in re.finditer(r'[Ss][Ee][Cc][Tt][Ii][Oo][Nn][Ss]?\s*=\s*\[(.{0,600}?)\]', p, re.S):
        print('  SEC 列表:', m.group(1)[:400])
        break

print()
print('=== ③ l2d_hud.js 是什么 ===')
h = io.open(ROOT + r'\gallery_src\l2d_hud.js',
            encoding='utf-8', errors='replace').read()
print('  行数:', h.count('\n'))
print('  前 12 行:')
for i, l in enumerate(h.split('\n')[:12], 1):
    print('   %2d| %s' % (i, l[:88]))
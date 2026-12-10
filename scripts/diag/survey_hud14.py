"""盘点 HUD 12 组的实际构成。

## ⚠️ 本脚本是**清单工具，不是验证**
```
不做断言、不断言真伪、退出码恒 0（除非环境不可用）。
它的输出需要人读，不能当"通过"的凭据。
若要看真正的验证，请跑 verify_*.py。
```
"""
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'

s = io.open(ROOT + r'\gallery_src\l2d_hud_data.js',
            encoding='utf-8', errors='replace').read()

print('=== ① l2d_hud_data.js 的 collect 返回字段 ===')
# 🔴 2026-12-10 审核修（P1-3）：原来的 s.find('return {') 会命中
#   JSDoc 里抄的 SIREN 源码（L452 `return { state, carried, rings: ... }`）
#   ⇒ 后续正则一条都匹配不到
#   改为：先定位 function collect，再在它的函数体内找 return {
_i_collect = s.find('function collect')
if _i_collect < 0:
    print('  找不到 function collect')
    sys.exit(1)
i = s.find('return {', _i_collect)
if i < 0:
    print('  collect 内找不到 return {')
    sys.exit(1)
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
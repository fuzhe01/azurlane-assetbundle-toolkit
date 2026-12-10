"""只读逐字读真源：live2ddrag.lua 的 checkClickAction / 30px 阈值。

## 铁律要求
「逐字读真源、实现真源」—— D18 修改前必须直接打开 lua 核对，
不能只信 l2d_game_constants.js 注释里转述的行号。
"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
LUA = r'D:\AzurLaneLuaScripts\CN\view\ship\live2ddrag.lua'

if not os.path.isfile(LUA):
    print('真源文件不存在:', LUA)
    sys.exit(1)

lines = io.open(LUA, encoding='utf-8', errors='replace').read().split('\n')
print('真源行数:', len(lines))

# 找 checkClickAction / 30 / 点击判定相关
hits = []
for i, l in enumerate(lines, 1):
    if re.search(r'checkClickAction|ClickAction|\b30\b|mouseInputDown|mouseInputUp', l):
        hits.append((i, l.strip()))

print()
print('=== checkClickAction 相关行（前 40 条）===')
for i, t in hits[:40]:
    print('  %5d| %s' % (i, t[:110]))

# 精确找 checkClickAction 函数体
print()
print('=== checkClickAction 函数体 ===')
start = None
for i, l in enumerate(lines):
    if re.search(r'function\s+.*checkClickAction', l):
        start = i
        break
if start is not None:
    for j in range(start, min(start + 30, len(lines))):
        print('  %5d| %s' % (j + 1, lines[j][:110]))
else:
    print('  未找到 function checkClickAction（可能叫别的名字）')
    # 找 30 常量附近
    for i, t in hits:
        if '30' in t:
            print('  --- 含 30 的上下文 L%d ---' % i)
            for j in range(max(0, i - 5), min(i + 6, len(lines))):
                print('  %5d| %s' % (j + 1, lines[j][:100]))
            break
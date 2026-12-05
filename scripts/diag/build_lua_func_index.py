"""生成机制对账表的骨架：自动抽取真源函数清单 + 行号范围。

## 目标
docs/MECHANISM_PARITY.md 的每一行都要有「真源文件:行号」，不许手填猜测。
本脚本只做**机械抽取**（函数名 + 起止行号 + 行数），语义与实现列留空由人工/后续填。

## 判据
每个函数必须给出：name / start_line / end_line / lines
                end_line = 下一个函数定义的 start_line - 1（或文件末）
"""
import io
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

LUA = r'D:\AzurLaneLuaScripts\CN\view\ship\live2ddrag.lua'
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))), '.diag', 'lua_func_index.json')

if not os.path.isfile(LUA):
    print('找不到 %s' % LUA)
    sys.exit(1)

lines = io.open(LUA, encoding='utf-8', errors='replace').read().split('\n')
total = len(lines)

# 抓 `slot0.NAME = function(` 或 `slot0.NAME = function (`
pat = re.compile(r'^\s*slot0\.(\w+)\s*=\s*function')
funcs = []
for i, ln in enumerate(lines, 1):
    m = pat.match(ln)
    if m:
        funcs.append({'name': m.group(1), 'start': i})

for k, f in enumerate(funcs):
    f['end'] = (funcs[k + 1]['start'] - 1) if k + 1 < len(funcs) else total
    f['lines'] = f['end'] - f['start'] + 1

print('== live2ddrag.lua 函数索引 ==')
print('  文件总行数: %d   函数数: %d' % (total, len(funcs)))
print()
print('  %-3s %-24s %-7s %-7s %s' % ('#', '函数', '起', '止', '行数'))
for k, f in enumerate(funcs, 1):
    print('  %-3d %-24s %-7d %-7d %d' % (k, f['name'], f['start'], f['end'], f['lines']))

os.makedirs(os.path.dirname(OUT), exist_ok=True)
json.dump({'file': LUA, 'total_lines': total, 'funcs': funcs},
          open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print()
print('  已写 %s（%d 个函数）' % (OUT, len(funcs)))

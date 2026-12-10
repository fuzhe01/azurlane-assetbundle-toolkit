"""独立核实审核员指出的断言4 错误。

## 审核员说
```
① 条件是 `~= 0`，不存在任何阈值常量（我写的 `> 阈值` 是臆造）
② 增量操作数是 `slot8 * rate`，不是差值（我把 rate 整段漏了）
③ slot8 在该分支内没有赋值
```
"""
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
P = r'D:\AzurLaneLuaScripts\CN\view\ship\live2ddrag.lua'
lines = io.open(P, encoding='utf-8', errors='replace').read().splitlines()

print('=== ① 逐字打印 L1205-1225（判断阈值与增量）===')
for n in range(1205, 1226):
    print('%5d| %s' % (n, lines[n - 1]))

print()
print('=== ② 核实：有无「阈值」常量 ===')
seg = '\n'.join(lines[1178:1223])   # type13 分支 1179-1223
print('  type13 分支内出现 "阈值"/"threshold" :',
      ('阈值' in seg) or ('threshold' in seg))
print('  type13 分支内 L1217 的完整条件:')
print('   ', repr(lines[1216]))
print('  是否含 "~= 0":', '~= 0' in lines[1216])

print()
print('=== ③ 核实：L1218 的增量表达式 ===')
print('   ', repr(lines[1217]))
print('  含 slot8:', 'slot8' in lines[1217])
print('  含 rate :', 'rate' in lines[1217])
print('  含 parameterTargetValue:', 'parameterTargetValue' in lines[1217])

print()
print('=== ④ 核实：slot8 在 type13 分支(1179-1223)内是否有赋值 ===')
assigns = [(i + 1, lines[i].strip())
           for i in range(1178, 1223)
           if re.search(r'\bslot8\s*=', lines[i])]
print('  type13 内 slot8 赋值处:', assigns if assigns else '无')

print()
print('=== ⑤ 全文件里 slot8 的所有赋值处（看它在哪被绑）===')
all_assigns = [(i + 1, lines[i].strip()[:80])
               for i in range(len(lines))
               if re.search(r'\bslot8\s*=', lines[i])]
for n, t in all_assigns:
    print('  L%-5d %s' % (n, t))

print()
print('=== ⑥ 核实：type13 分支的准确边界 ===')
chain = []
for i, l in enumerate(lines, 1):
    s = l.strip()
    if s.startswith('elseif slot1 ==') or s.startswith('if slot1 =='):
        m = re.search(r'(DRAG_\w+)', s)
        if m:
            chain.append((i, m.group(1)))
for k, (n, c) in enumerate(chain):
    end = chain[k + 1][0] - 1 if k + 1 < len(chain) else '?'
    mark = '  ← type13' if 'WITH_PARAMETER' in c else (
        '  ← type14' if 'DOWN_UP' in c else '')
    print('  %-36s %5d .. %-5s%s' % (c, n, end, mark))
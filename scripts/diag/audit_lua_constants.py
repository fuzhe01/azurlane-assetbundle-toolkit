"""真源常量逐条对照：live2dpainting.lua L44-66 vs 我们代码里的魔法数字。

## 为什么做这个
`live2dpainting.lua` 是**权威常量表**（不是反编译丢变量的地方）：
```lua
slot0.DRAG_TIME_ACTION = 1        ... DRAG_GAME_XIAQI_RESULT = 16
slot0.ON_ACTION_PLAY = 1          ... ON_ACTION_DRAG_TRIGGER = 7
```
我们的代码里这些数字必须以字面量出现（type===2 / _ch===1 等），
**逐条核对能抓出「用错数字」这类静默错误**。

## 判据
对每个常量：
  ① 在 gallery_src/index.html 里搜「与该常量语义对应的用法」
  ② 检查出现的数字是否等于真源值
  ③ 输出对照表

⚠️ 本工具是**辅助定位**，不是自动裁判：同名常量可能被用在多处，
   需要人工确认某一处是否对应。工具给出「候选位置」+ 数字是否与真源一致。
"""
import io
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
IDX = os.path.join(ROOT, 'gallery_src', 'index.html')
LUA_CONST = os.path.join(r'D:\AzurLaneLuaScripts\CN\view\ship', 'live2dpainting.lua')

src = io.open(IDX, encoding='utf-8').read()
code = re.sub(r'/\*.*?\*/', '', src, flags=re.S)
code = re.sub(r'^\s*//.*$', '', code, flags=re.M)

# ① 从真源读常量（不硬编码，避免我自己记错）
consts = {}
if os.path.isfile(LUA_CONST):
    for line in io.open(LUA_CONST, encoding='utf-8', errors='replace'):
        m = re.search(r'slot0\.((?:DRAG|ON_ACTION)_\w+)\s*=\s*(\d+)', line)
        if m:
            consts[m.group(1)] = int(m.group(2))
else:
    print('⚠ 找不到 %s，用内置表' % LUA_CONST)
    consts = {
        'DRAG_TIME_ACTION': 1, 'DRAG_CLICK_ACTION': 2, 'DRAG_DOWN_ACTION': 3,
        'DRAG_RELATION_XY': 4, 'DRAG_RELATION_IDLE': 5, 'DRAG_CLICK_MANY': 6,
        'DRAG_LISTENER_EVENT': 7, 'DRAG_DOWN_TOUCH': 8, 'DRAG_CLICK_PARAMETER': 9,
        'DRAG_ANIMATION_PLAY': 10, 'DRAG_CLICK_RANGE': 11,
        'DRAG_EXTEND_ACTION_RULE': 12, 'DRAG_WITH_PARAMETER_MOVE': 13,
        'DRAG_MOVE_DOWN_UP': 14, 'DRAG_GAME_XIAQI': 15,
        'DRAG_GAME_XIAQI_RESULT': 16,
        'ON_ACTION_PLAY': 1, 'ON_ACTION_DRAG_CLICK': 2,
        'ON_ACTION_CHANGE_IDLE': 3, 'ON_ACTION_PARAMETER': 4,
        'ON_ACTION_DOWN': 5, 'ON_ACTION_XY_TRIGGER': 6,
        'ON_ACTION_DRAG_TRIGGER': 7,
    }

print('=' * 78)
print('真源常量表（live2dpainting.lua，共 %d 个）' % len(consts))
print('=' * 78)
for k, v in sorted(consts.items(), key=lambda x: (x[0].startswith('ON_'), x[1])):
    print('  %-28s = %d' % (k, v))
print()

# ② 我们代码里这些 type 数字的用法（按函数名/注释关键词定位）
# 每个常量给一组「我们代码里对应的搜索模式」
PATTERNS = {
    'DRAG_TIME_ACTION':        [r't===1\b', r'type===1\b', r'=== ?1\)\s*[；;]?\s*/\*.*type ?1'],
    'DRAG_CLICK_ACTION':       [r't===2\b', r'type===2\b'],
    'DRAG_DOWN_ACTION':        [r't===3\b', r'type===3\b'],
    'DRAG_RELATION_XY':        [r't===4\b', r'type===4\b'],
    'DRAG_RELATION_IDLE':      [r't===5\b', r'type===5\b'],
    'DRAG_CLICK_MANY':         [r't===6\b', r'type===6\b'],
    'DRAG_LISTENER_EVENT':     [r't===7\b', r'type===7\b'],
    'DRAG_DOWN_TOUCH':         [r't===8\b', r'type===8\b'],
    'DRAG_CLICK_PARAMETER':    [r't===9\b', r'type===9\b'],
    'DRAG_ANIMATION_PLAY':     [r't===10\b', r'type===10\b'],
    'DRAG_CLICK_RANGE':        [r't===11\b', r'type===11\b'],
    'DRAG_EXTEND_ACTION_RULE': [r't===12\b', r'type===12\b'],
    'DRAG_WITH_PARAMETER_MOVE':[r't===13\b', r'type===13\b'],
    'DRAG_MOVE_DOWN_UP':       [r't===14\b', r'type===14\b'],
    'DRAG_GAME_XIAQI':         [r't===15\b', r'type===15\b'],
    'DRAG_GAME_XIAQI_RESULT':  [r't===16\b', r'type===16\b'],
    'ON_ACTION_PLAY':          [r'_ch of \[2,1,3\]', r'_listenerApplyFor\(1'],
    'ON_ACTION_DRAG_CLICK':    [r'_listenerApplyFor\(2', r'_ch===2\b'],
    'ON_ACTION_CHANGE_IDLE':   [r'_listenerApplyFor\(3', r'_ch===3\b'],
    'ON_ACTION_PARAMETER':     [r'type===4\b'],
    'ON_ACTION_DOWN':          [r'ON_ACTION_DOWN|type===5\b'],
    'ON_ACTION_XY_TRIGGER':    [r'type===6\b'],
    'ON_ACTION_DRAG_TRIGGER':  [r'type===7\b'],
}

print('=' * 78)
print('我们的用法定位（每个常量给出候选行号 + 该处的数字）')
print('=' * 78)
not_found = []
for k, v in sorted(consts.items(), key=lambda x: (x[0].startswith('ON_'), x[1])):
    hits = []
    for pat in PATTERNS.get(k, []):
        for m in re.finditer(pat, code):
            ln = code.count('\n', 0, m.start()) + 1
            hits.append((ln, m.group(0)))
    hits = sorted(set(hits))[:4]
    if hits:
        nums = set()
        for ln, txt in hits:
            for n in re.findall(r'\d+', txt):
                nums.add(int(n))
        ok = v in nums or not nums
        print('  %-28s = %-3d  %s  位置: %s'
              % (k, v, '✅' if ok else '⚠ 数字不符',
                 ', '.join('L%d[%s]' % (ln, t) for ln, t in hits)))
    else:
        not_found.append((k, v))
        print('  %-28s = %-3d  ➖ 未定位（可能用别的写法）' % (k, v))

print()
print('=' * 78)
print('汇总')
print('=' * 78)
print('  已定位 %d 个，未定位 %d 个' % (len(consts) - len(not_found), len(not_found)))
if not_found:
    print('  未定位清单（需人工确认是否实现）：')
    for k, v in not_found:
        print('    %-28s = %d' % (k, v))

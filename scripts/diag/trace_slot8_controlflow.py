"""最终判定：L1218 执行时 slot8 的真实值。

## 已确认
```
① 反编译器统一省略 local（3 个文件顶层 local 全为 0）
② slotN 是「每函数独立寄存器」，不是真全局
⇒ slot8 在 updateTrigger 内 = 本函数内最近一次赋值的值
```

## 本函数(updateTrigger, L983..L1266)内 slot8 的赋值只有 2 处
```
L1081  slot8 = slot4[2]
L1099  for slot8 = 1, #slot0.actionTrigger.const_fit do
```

## 要回答
```
走到 L1218（type13 分支）时，最近执行过的 slot8 赋值是哪个？
```
关键：L1081 和 L1099 分别在哪个控制流分支里？它们会不会在 type13 路径上执行？
"""
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
P = r'D:\AzurLaneLuaScripts\CN\view\ship\live2ddrag.lua'
lines = io.open(P, encoding='utf-8', errors='replace').read().split('\n')

FUNC_START, FUNC_END = 983, 1266


def ind(n):
    s = lines[n - 1]
    return len(s) - len(s.lstrip('\t'))


print('=== updateTrigger 的顶层 if/elseif 链（决定 slot8 赋值是否执行）===')
# 找 L983..L1266 里 indent<=2 的 if/elseif/else
chain = []
for n in range(FUNC_START, FUNC_END + 1):
    s = lines[n - 1]
    t = s.strip()
    if not t:
        continue
    i = ind(n)
    if i <= 2 and (t.startswith('if ') or t.startswith('elseif ') or
                   t == 'else' or t.startswith('else ')):
        chain.append((n, i, t[:88]))
for n, i, t in chain:
    mark = ''
    if 'DRAG_WITH_PARAMETER_MOVE' in t:
        mark = '   ← type13 (D24)'
    elif 'DRAG_MOVE_DOWN_UP' in t:
        mark = '   ← type14'
    elif 'const_fit' in t:
        mark = '   ← const_fit 分支'
    print('  L%-5d i=%d  %s%s' % (n, i, t, mark))

print()
print('=== slot8 两处赋值所在的控制流位置 ===')
for target in (1081, 1099):
    print()
    print('--- L%d ---' % target)
    print('  内容: %r' % lines[target - 1].strip()[:95])
    # 往上找最近的 <=2 缩进的 if/elseif
    for n in range(target - 1, FUNC_START - 1, -1):
        t = lines[n - 1].strip()
        if not t:
            continue
        i = ind(n)
        if i <= 2 and (t.startswith('if ') or t.startswith('elseif ') or t == 'else'):
            print('  所在分支: L%d i=%d  %s' % (n, i, t[:80]))
            break

print()
print('=== 判断：type13 分支(L1179..L1223)是否在 L1081/L1099 的分支内 ===')
# type13 分支的 if 行是 L1178 左右（elseif slot1 == DRAG_WITH_PARAMETER_MOVE）
t13 = None
for n in range(FUNC_START, FUNC_END + 1):
    if 'DRAG_WITH_PARAMETER_MOVE' in lines[n - 1] and lines[n - 1].strip().startswith('elseif'):
        t13 = n
        break
print('  type13 elseif 在 L%d, 缩进=%d' % (t13, ind(t13)))

print()
print('=== 结论推导 ===')
if t13:
    print('  type13 分支（L%d）与 L1081/L1099 是否同一条 if 链:')
    for n in (1078, 1096):
        pass
    # 打印 1060-1105 看结构
    print()
    print('  L1060..L1105 结构：')
    for n in range(1060, 1106):
        s = lines[n - 1]
        t = s.strip()
        if not t:
            continue
        i = ind(n)
        if i <= 3:
            print('    L%-5d i=%d  %s' % (n, i, t[:80]))
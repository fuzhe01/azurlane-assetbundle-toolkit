"""精确确定 slot8 在 type13 分支执行点的值。

## 为什么之前搞不清
```
live2ddrag.lua 是**反编译产物**（unluac 类），slot0..slotN 是**寄存器名**。
同一个 slot8 在不同函数里是不同变量，但在**同一函数内是同一个 local 槽**。
⇒ 必须：
  ① 确定 updateTrigger 函数的作用域（起止行）
  ② 列出该作用域内 slot8 的所有赋值
  ③ 判断 L1218 执行时 slot8 是哪个值
```

## 方法
```
① 读 tab 缩进，找 updateTrigger 的定义行
② 用缩进层次算函数体的结束行
③ 在该范围内 grep slot8 的赋值
```
"""
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
P = r'D:\AzurLaneLuaScripts\CN\view\ship\live2ddrag.lua'
lines = io.open(P, encoding='utf-8', errors='replace').read().split('\n')


def indent(s):
    return len(s) - len(s.lstrip('\t'))


print('=== ① 找 updateTrigger 定义 ===')
def_line = None
for i, l in enumerate(lines):
    if re.search(r'slot0\.updateTrigger\s*=\s*function', l):
        def_line = i
        print('  L%d (indent=%d): %s' % (i + 1, indent(l), l.strip()[:80]))
        break

if def_line is None:
    print('  未找到 updateTrigger')
    sys.exit(1)

# ② 算函数体结束：找 indent 小于等于 def_line 的下一个非空行
base = indent(lines[def_line])
end_line = len(lines) - 1
for i in range(def_line + 1, len(lines)):
    l = lines[i]
    if not l.strip():
        continue
    if indent(l) <= base:
        end_line = i - 1
        print('\n=== ② 函数体 L%d..L%d（结束于下一个 indent<=%d 的行 L%d）==='
              % (def_line + 1, end_line + 1, base, i + 1))
        print('  结束行内容: %r' % lines[i].strip()[:70])
        break

# ③ 在该范围内找 slot8 赋值
print()
print('=== ③ updateTrigger 作用域内 slot8 的所有出现 ===')
occurrences = []
for i in range(def_line, end_line + 1):
    if re.search(r'\bslot8\b', lines[i]):
        occurrences.append((i + 1, lines[i].strip()[:100]))

assigns = [(n, t) for n, t in occurrences if re.search(r'\bslot8\s*=(?!=)', t)]
reads = [(n, t) for n, t in occurrences if n not in {a[0] for a in assigns}]

print('  赋值 %d 处:' % len(assigns))
for n, t in assigns:
    mark = '  ← type13 内' if 1179 <= n <= 1223 else ''
    print('    L%-5d %s%s' % (n, t, mark))

print()
print('  读取 %d 处（前 10）:' % len(reads))
for n, t in reads[:10]:
    mark = '  ← type13 内' if 1179 <= n <= 1223 else ''
    print('    L%-5d %s%s' % (n, t, mark))

# ④ 关键：L1218 之前，最近的 slot8 赋值是哪个
print()
print('=== ④ L1218 之前最近的 slot8 赋值 ===')
before = [a for a in assigns if a[0] < 1218]
if before:
    n, t = before[-1]
    print('  L%d: %s' % (n, t))
    print('  ⇒ 若在 updateTrigger 作用域内，L1218 执行时 slot8 = 该值')
    # 判断是否在同作用域
    in_scope = def_line + 1 <= n <= end_line + 1
    print('  ⇒ 该赋值是否在 updateTrigger 作用域内: %s' % in_scope)
else:
    print('  L1218 之前没有任何 slot8 赋值')
    print('  ⇒ slot8 在该函数内**从未被赋值**，是未初始化/继承的寄存器')

# ⑤ 检查 Lua 的 local 声明
print()
print('=== ⑤ updateTrigger 内是否有 local slot8 声明 ===')
local_decl = [(i + 1, lines[i].strip())
              for i in range(def_line, end_line + 1)
              if re.search(r'\blocal\b.*\bslot8\b', lines[i])]
print('  local 声明:', local_decl if local_decl else '无')

# ⑥ 看 updateTrigger 的参数列表（slot8 是否是参数）
print()
print('=== ⑥ updateTrigger 的签名 ===')
print('  %r' % lines[def_line].strip())
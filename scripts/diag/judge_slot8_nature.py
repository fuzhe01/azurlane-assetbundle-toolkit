"""判定 slot8 是「真全局」还是「反编译器把 local 抬成全局」。

## 为什么必须判这个
```
若是真全局 ⇒ 运行时值取决于最近一次执行过的赋值（不可静态确定，但可运行时观察）
若是反编译器把 local 抬成全局 ⇒ 实际是某个局部变量，需要从字节码/上下文还原
```

## 判据
```
① 统计本文件所有函数的「寄存器最大编号」
   若每个函数都有自己的 slot0..slotN 且编号不跨函数复用 ⇒ 更像"每函数独立寄存器"
② 看是否有 `local slotN` 声明（若全无 ⇒ 反编译器省略了 local）
③ 看是否有 `_ENV`/`getfenv` 之类的显式全局访问
④ 对比：同仓库其它 lua 是否有 local 声明（判断反编译器是否会输出 local）
```
"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
P = r'D:\AzurLaneLuaScripts\CN\view\ship\live2ddrag.lua'
lines = io.open(P, encoding='utf-8', errors='replace').read().split('\n')

print('=== ① 本文件是否出现 `local` 关键字 ===')
locals_ = [(i + 1, l.strip()[:70]) for i, l in enumerate(lines)
           if re.search(r'^\s*local\b', l)]
print('  顶层 local 声明: %d 处' % len(locals_))
for n, t in locals_[:5]:
    print('    L%-5d %s' % (n, t))

print()
print('=== ② 所有函数定义 + 其内部用到的最大 slotN ===')
func_lines = [(i + 1, l) for i, l in enumerate(lines)
              if re.search(r'=\s*function\s*\(', l)]
print('  函数定义 %d 个（前 6）:' % len(func_lines))
for n, t in func_lines[:6]:
    print('    L%-5d %s' % (n, t.strip()[:76]))

print()
print('=== ③ 各函数块内 slotN 的最大编号（抽样前 5 个函数）===')
for k, (n, t) in enumerate(func_lines[:5]):
    base_ind = len(t) - len(t.lstrip('\t'))
    end = len(lines)
    for j in range(n, len(lines)):
        s = lines[j]
        if not s.strip():
            continue
        if (len(s) - len(s.lstrip('\t'))) <= base_ind:
            end = j
            break
    body = '\n'.join(lines[n:end])
    slots = [int(m) for m in re.findall(r'\bslot(\d+)\b', body)]
    mx = max(slots) if slots else -1
    print('    L%-5d %-46s 块 L%d..L%d  最大 slot%d'
          % (n, t.strip()[:44], n, end, mx))

print()
print('=== ④ 同仓库其它文件是否有 local（判断反编译器习惯）===')
sample = [
    r'view\ship\live2d.lua',
    r'view\ship\live2dpainting.lua',
    r'view\ship\live2ddrag.lua',
]
for rel in sample:
    p = os.path.join(r'D:\AzurLaneLuaScripts\CN', rel)
    if not os.path.isfile(p):
        print('  %-28s 不存在' % rel)
        continue
    txt = io.open(p, encoding='utf-8', errors='replace').read()
    nl = len(re.findall(r'(?m)^\s*local\b', txt))
    ns = len(re.findall(r'\bslot\d+\b', txt))
    print('  %-28s 顶层 local %-5d 处   slotN 引用 %-6d 次' % (rel, nl, ns))

print()
print('=== ⑤ 是否有 _ENV / getfenv / rawset 之类显式全局访问 ===')
pat = re.compile(r'_ENV|getfenv|setfenv|rawset|rawget')
hits = [(i + 1, l.strip()[:74]) for i, l in enumerate(lines) if pat.search(l)]
print('  命中:', hits[:6] if hits else '无')

print()
print('=== 结论 ===')
print('''  若 ① 顶层 local = 0 且 ④ 同仓库其它文件也几乎无 local
     ⇒ 反编译器**统一省略 local 声明**，slotN 实际是"每函数独立寄存器"
     ⇒ slot8 在 updateTrigger 内**不被其它函数的赋值污染**
     ⇒ L1218 执行时 slot8 = 本函数内最近一次赋值的值

  若 ① 有 local 且其它文件也有
     ⇒ 本文件缺 local 是特例，slot8 可能真是全局''')
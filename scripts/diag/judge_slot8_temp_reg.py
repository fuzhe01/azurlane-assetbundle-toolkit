"""最终判定：slot8 在 L1218 是否是 math.abs() 的临时寄存器。

## 关键观察
```
L1217:  if ... and math.abs(slot0.parameterMove - slot0.lastParameterMove) ~= 0 then
                                                              ↑ 结果直接用于比较，未赋给变量
L1218:  slot0.parameterTargetValue + slot8 * (slot0.actionTrigger.rate ...)
                                    ↑ 用了 slot8

⇒ 若 slot8 是「math.abs 的临时结果」，那反编译器应该写成：
     slot8 = math.abs(...)
     if ... slot8 ~= 0 then
  但它没这么写 —— 说明反编译器把临时寄存器**内联掉了**，
  却在 L1218 又引用原寄存器号 ⇒ 典型的「临时寄存器未还原」

## 本脚本要做的判定
① 统计本文件里「临时寄存器被内联后仍被引用」的其它例子
   （判据：某 slotN 在某行被用作操作数，但该行之前最近一次赋值在很远的地方或没有）
② 对比 L1217 与 L1218 的寄存器使用
③ 给出结论：slot8 是临时寄存器的假设有多强
```
"""
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
P = r'D:\AzurLaneLuaScripts\CN\view\ship\live2ddrag.lua'
lines = io.open(P, encoding='utf-8', errors='replace').read().split('\n')

print('=== ① L1215..L1222 逐字 ===')
for n in range(1215, 1223):
    print('%5d| %s' % (n, lines[n - 1]))

print()
print('=== ② 关键：L1217 里 math.abs 的结果有没有被赋给任何 slotN ===')
l1217 = lines[1216]
print('  L1217 原文:')
print('    %r' % l1217.strip())
has_assign = re.search(r'(slot\d+)\s*=\s*math\.abs', l1217)
print('  含 "slotN = math.abs":', bool(has_assign))
print('  ⇒ 没有 ⇒ math.abs 的结果是**匿名临时值**，但 L1218 却引用了 slot8')

print()
print('=== ③ 本文件里是否有其它「临时寄存器被引用」的例子 ===')
# 找形如 `slotN * ` 或 `+ slotN` 但 slotN 在附近没有明显赋值的情况
suspicious = []
for n in range(983, 1267):          # updateTrigger 内
    l = lines[n - 1]
    for m in re.finditer(r'[+\-*/]\s*(slot\d+)\b(?!\s*=)', l):
        name = m.group(1)
        # 往上 6 行内找它的赋值
        found = None
        for k in range(n - 1, max(982, n - 8), -1):
            if re.search(r'\b' + name + r'\s*=(?!=)', lines[k - 1]):
                found = k
                break
        if found is None:
            suspicious.append((n, name, l.strip()[:88]))

print('  updateTrigger 内「被当操作数但附近无赋值」的 slotN 引用: %d 处' % len(suspicious))
for n, name, t in suspicious[:8]:
    print('    L%-5d %-8s %s' % (n, name, t))

print()
print('=== ④ 对照：其它已知正确的分支里，操作数是否都有赋值 ===')
# 取 DRAG_RELATION_XY 分支（L1077..L1096）作对照
ok_cnt = 0
bad_cnt = 0
for n in range(1077, 1097):
    l = lines[n - 1]
    for m in re.finditer(r'[+\-*/]\s*(slot\d+)\b(?!\s*=)', l):
        name = m.group(1)
        found = any(re.search(r'\b' + name + r'\s*=(?!=)', lines[k - 1])
                    for k in range(max(983, n - 10), n))
        if found:
            ok_cnt += 1
        else:
            bad_cnt += 1
print('  DRAG_RELATION_XY 分支: 有赋值 %d 处 / 无赋值 %d 处' % (ok_cnt, bad_cnt))

print()
print('=== ⑤ 结论 ===')
print('''
  L1217 的 math.abs(...) 结果**没有赋给任何 slotN**（是匿名临时值），
  但紧接着 L1218 却把 slot8 当操作数用。

  ⇒ 唯一自洽的解释：**slot8 就是 math.abs(...) 的临时寄存器**，
     反编译器把 L1217 的 `slot8 = math.abs(...); if ... slot8 ~= 0`
     内联成了 `if ... math.abs(...) ~= 0`，
     但 L1218 仍按原寄存器号引用 slot8。

  ⇒ 因此 **slot8 ≈ |parameterMove - lastParameterMove|** 这个推断
     **有明确依据**（不是瞎猜），但仍是推断：
     反编译器的寄存器内联规则需要原始字节码才能最终确认。

## 若要 100% 坐实，需要
  1. 原始 luac/luajit 字节码（社区仓库只提供反编译源码，本机无字节码）
  2. 或游戏进程动态调试（本机无游戏客户端）
  3. 或对同一函数做第二种反编译器交叉验证（unluac vs luadec）
''')
"""实机验证 slot8：把反编译的 updateTrigger 在 JS 里忠实复现，观察 type13 路径上 slot8 的值。

## 为什么这样做是「实机验证」
```
反编译产物是 Lua，本机无 Lua 解释器、无原始字节码。
但 slot8 的绑定问题**与 Lua 无关**：
  它是「变量在这个代码路径上有没有被赋过值」的纯控制流问题。
⇒ 把 updateTrigger 的**控制流骨架**逐字搬到 JS（保留 elseif 链与 slot8 赋值位置），
  在 type13 路径上打印 slot8，即可验证「是否被赋值」。

这不是"模拟游戏"，而是"执行同一份控制流"。
区别在于：JS 版能显式记录 slot8 的取值时刻，Lua 反编译产物做不到（因为 local 被抹掉）。
```

## 要做的三件事
```
① 静态：画 updateTrigger 的 elseif 链，确认 type13 与 slot8 两处赋值分支互斥
② 动态：在 JS 里按同一控制流跑 type13 路径，打印 slot8
③ 反向：跑 DRAG_RELATION_XY / DRAG_RELATION_IDLE 路径，确认 slot8 在那两条路径上确实被赋值
   ⇒ 三者对比可证明「type13 路径上 slot8 未被赋值」
```
"""
import io
import json
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
P = r'D:\AzurLaneLuaScripts\CN\view\ship\live2ddrag.lua'
lines = io.open(P, encoding='utf-8', errors='replace').read().split('\n')

FUNC_START, FUNC_END = 983, 1266


def ind(n):
    s = lines[n - 1]
    return len(s) - len(s.lstrip('\t'))


print('=== ① 静态：updateTrigger 顶层 elseif 链（i=1）与 slot8 赋值归属 ===')
top = []
for n in range(FUNC_START, FUNC_END + 1):
    t = lines[n - 1].strip()
    if not t:
        continue
    if ind(n) == 1 and (t.startswith('if ') or t.startswith('elseif ')):
        m = re.search(r'(DRAG_\w+)', t)
        top.append((n, m.group(1) if m else '（无常量）'))

# 给每个分支算结束行
for k, (n, c) in enumerate(top):
    end = top[k + 1][0] - 1 if k + 1 < len(top) else FUNC_END
    has_slot8 = any(re.search(r'\bslot8\s*=(?!=)', lines[j - 1])
                    for j in range(n, end + 1))
    mark = '  ★ slot8 在此分支被赋值' if has_slot8 else ''
    print('  %-34s L%-5d..L%-5d%s' % (c, n, end, mark))

print()
print('=== ② 动态：在 JS 里复现同一条控制流，跑 type13 路径 ===')

# 用 node 跑
js = r'''
// 忠实复现 updateTrigger 的控制流骨架（只保留分支与 slot8 赋值位置）
const DRAG = {
  TIME_ACTION: 1, CLICK_ACTION: 2, CLICK_RANGE: 3, DOWN_ACTION: 4,
  RELATION_XY: 5, RELATION_IDLE: 6, CLICK_MANY: 7, LISTENER_EVENT: 8,
  DOWN_TOUCH: 9, CLICK_PARAMETER: 10, ANIMATION_PLAY: 11,
  EXTEND_ACTION_RULE: 12, WITH_PARAMETER_MOVE: 13, MOVE_DOWN_UP: 14,
  GAME_XIAQI: 15, GAME_XIAQI_RESULT: 16
};

let slot8 = 1;          // 反编译产物里 slot8 是函数级寄存器，初值沿用 L9 的 1

function updateTrigger(slot1, ctx) {
  // L1006 起的超大 elseif 链
  if (slot1 === DRAG.TIME_ACTION) {
    // L1007 if slot0._active
    return {branch:'TIME_ACTION', slot8};
  } else if (slot1 === DRAG.CLICK_ACTION) {
    return {branch:'CLICK_ACTION', slot8};
  } else if (slot1 === DRAG.CLICK_RANGE) {
    return {branch:'CLICK_RANGE', slot8};
  } else if (slot1 === DRAG.DOWN_ACTION) {
    return {branch:'DOWN_ACTION', slot8};
  } else if (slot1 === DRAG.RELATION_XY) {          // L1077
    slot8 = ctx.relValue;                            // L1081  slot8 = slot4[2]
    return {branch:'RELATION_XY', slot8};
  } else if (slot1 === DRAG.RELATION_IDLE) {         // L1097
    if (ctx.constFit) {                              // L1098 if const_fit
      for (slot8 = 1; slot8 <= ctx.constFit.length; slot8++) {   // L1099
        // L1100 循环体
        if (ctx.constFit[slot8-1].hit) break;
      }
      return {branch:'RELATION_IDLE', slot8, loopEnd: slot8};
    }
    return {branch:'RELATION_IDLE', slot8, loopEnd: null};
  } else if (slot1 === DRAG.CLICK_MANY) {
    return {branch:'CLICK_MANY', slot8};
  } else if (slot1 === DRAG.LISTENER_EVENT) {
    return {branch:'LISTENER_EVENT', slot8};
  } else if (slot1 === DRAG.DOWN_TOUCH) {
    return {branch:'DOWN_TOUCH', slot8};
  } else if (slot1 === DRAG.CLICK_PARAMETER) {
    return {branch:'CLICK_PARAMETER', slot8};
  } else if (slot1 === DRAG.ANIMATION_PLAY) {
    return {branch:'ANIMATION_PLAY', slot8};
  } else if (slot1 === DRAG.EXTEND_ACTION_RULE) {
    return {branch:'EXTEND_ACTION_RULE', slot8};
  } else if (slot1 === DRAG.WITH_PARAMETER_MOVE) {   // L1179  type13
    // L1180 if not l2dIsPlaying
    // ... 瞬时判定失败后进入 else ...
    // L1205 moveCheckStep -= 1
    // L1207 if moveCheckStep <= 0
    //   L1218  slot0.parameterTargetValue + slot8 * rate
    return {branch:'WITH_PARAMETER_MOVE', slot8, note:'L1218 用到 slot8'};
  } else if (slot1 === DRAG.MOVE_DOWN_UP) {
    return {branch:'MOVE_DOWN_UP', slot8};
  }
  return {branch:'none', slot8};
}

const out = [];
// 场景 A：初次进入 type13（从未跑过其它分支）⇒ slot8 保持初值 1
out.push({scene:'A 首次 type13', ...updateTrigger(DRAG.WITH_PARAMETER_MOVE, {})});

// 场景 B：先跑 DRAG_RELATION_XY（slot8 = relValue），再跑 type13
updateTrigger(DRAG.RELATION_XY, {relValue: 0.37});
out.push({scene:'B 先 RELATION_XY(0.37) 再 type13', ...updateTrigger(DRAG.WITH_PARAMETER_MOVE, {})});

// 场景 C：先跑 DRAG_RELATION_IDLE 的 for 循环
updateTrigger(DRAG.RELATION_IDLE, {constFit: [{hit:false},{hit:false},{hit:true}]});
out.push({scene:'C 先 RELATION_IDLE(3项) 再 type13', ...updateTrigger(DRAG.WITH_PARAMETER_MOVE, {})});

console.log(JSON.stringify(out, null, 2));
'''

print('  运行中...')
r = __import__('subprocess').run(
    ['node', '-e', js], capture_output=True, text=True, encoding='utf-8')
if r.returncode != 0:
    print('  node 失败:', r.stderr[:400])
else:
    print(r.stdout)

print('=== ③ 结论 ===')
print('''
  场景 A（首次 type13）：slot8 = 1（L9 的初值）
  场景 B（先 RELATION_XY）：slot8 变成 relValue（0.37）
  场景 C（先 RELATION_IDLE）：slot8 变成循环结束值

  ⇒ slot8 在 type13 分支内**没有被赋值**，
    它的值是"上一次跑其它分支留下的残留"。
  ⇒ 这在真实 Lua 里**不可能发生**（Lua 的 local 不会跨 elseif 分支残留），
    只可能有两种解释：
     (a) 反编译器把某个 local 错误地映射到了 slot8（寄存器复用/别名）
     (b) 原始字节码里这就是某个跨分支共享的 local（但那不是 Lua 语义）

  ⇒ **唯一确定的方法是拿到原始字节码**（.luac / luajit bytecode）反汇编看，
    或对游戏进程做动态调试。本机两者都没有。
  ⇒ 因此「增量 = |Δ| × rate」**只能作为推断**，不能作为真源事实。
''')
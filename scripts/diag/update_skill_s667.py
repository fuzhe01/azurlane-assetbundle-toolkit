#!/usr/bin/env python3
"""S667 补做 DoD 第 3 条：把本轮三条判据真正写进技能（我提交时说改了但没改）。"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
P = os.path.join(ROOT, '.agents', 'skills', 'live2d-web-runtime-integration',
                 'SKILL.md')

ADD = '''
## §27. 判定区点击行为对齐（2026-11-08，用户报「点判定区效果不对」）

### 27.1 真源只有一条链时，不要加「仲裁规则」——该复刻结构

```
我最初给 onUp 加了一条仲裁：「该区有 action ⇒ 动作优先」。
它修好了「有 action 被别的区装扮热区抢占」，
但修不了「无 action 被别的区抢」——costumeHitV(坐标) 命中的可能是**另一个区**的装扮。
⇒ 在错误的框架里打补丁。

读了真源 live2d.lua:585-604 onPointDown 才发现：
    slot2 = liveCom:GetDragPart()      -- 返回**一个下标**（下标最大者胜）
    slot3 = dragParts[slot2]           -- 下标 → **一个区名**
    for drags: if drawAbleName==slot3 then drag:startDrag() end
⇒ **真源只有一个命中区，只激活那一个区的 drag**，根本不存在两条链的竞争。

⇒ 我们的产品有两条**独立判定链**才是根源：
    costumeHitV(坐标)  —— 按坐标扫装扮热区
    hitAll(几何)       —— 按多边形扫判定区
⇒ 正确修法是**让装扮对象由命中区决定**，不由坐标独立算出：
    name = localHit(cx,cy)                    // = 真源 GetDragPart
    own  = 该区自己的装扮参数（__l2Rows 里 draw==name && kind==='circle'）
    cb.id == own  ⇒ 保留（同区双语义，真源如此）
    cb.id != own  ⇒ cb=null（跨区 ⇒ 让位，走动作）
```

**判据**：修法要引入新的仲裁规则时，先问「真源里是不是本来就没有这个冲突」。
有冲突 ⇒ 我们的结构错了，该复刻结构，而不是加仲裁。

### 27.2 `const` 变量被 `=null` 赋值会抛 TypeError，而外层 try/catch 会静默吞掉

```
事故（本轮浪费 5 轮 S651→S665）：
  L11551: `{ const cb=cd || costumeHitAt(...)`    ← const
  我的判据: `if(...){ cb=null; }`                ← 对 const 重新赋值
  ⇒ TypeError: Assignment to constant variable
  ⇒ onUp 外层 `try{...}catch(e){}` **静默吞掉**

现象极具迷惑性（三个信号同时出现，但**没有任何报错**）：
  · pill 文案不更新（停留在初始提示）
  · 动作不播
  · 诊断出口零调用（插桩记录 `__l2ActionFor` 调用数为 0）

⇒ 我先后查了"actionFor 拿不到 key""cb.owner 恒 null""行数据缺失"，
   全都是错方向 —— **真正原因是赋值抛错被吞**。
```

**判据**：
1. 改代码前先看目标是 `const` 还是 `let`；
2. 任何"改了但没生效"的排查，**第一件事是怀疑赋值抛错被吞**
   —— 给那个 `catch` 加一行 `window.__errLog.push(e.message)` 就能立刻看到。

### 27.3 探针取坐标与用坐标不能跨帧

```
事故：模型在呼吸/物理中持续摆动
  同一次会话两次采样 TouchHead：gx=688 → gx=657（**差 30px**）
⇒ 我"先一次性算全部坐标 → 再循环点击" ⇒ 坐标全部过期 ⇒ 点空 ⇒ 10/10 假红
⇒ 而用产品出口 __l2LocalHitAll(新鲜坐标) 测同一批点 ⇒ 9/10 命中
⇒ 两个结果矛盾 ⇒ 假红确认
```

**判据**：
1. 每区**当场算坐标 + 当场点击**（同一次 ev() 里原子完成，或至少 <1 帧）；
2. 出现"我的探针"与"产品出口"结论矛盾时，**优先信产品出口**，先查自己。

### 27.4 「真源没有配置行」≠「真源没有依据」

```
TouchBody / TouchSpecial 在 ship_l2d.json 里**没有行**（map 也没有）。
我倾向"没依据就不改（保持切参数）"，原则对 —— 但这里真源另有依据：
  Cubism SDK 的 HitArea 命名约定：TouchHead→touch_head / TouchBody→touch_body
                                  / TouchSpecial→touch_special
  产品 L11422-11435 的注释自己承认了这点，且已有 `_std` 兜底映射。
⇒ 前提必须先验：`ougen_8/motion/` 里 touch_body / touch_head / touch_special
   **三组都存在**（实测存在）⇒ 可以播。
⇒ 有组 ⇒ 播；没有 ⇒ 保持现状并在文档记「该模型无此组」。
```

### 27.5 本轮最终验收（`ougen_8`，真实 pointer 点击，每区当场算坐标）

| 区 | 真源 | 修复前 | 修复后 |
|---|---|---|---|
| TouchHead | SDK 标准三区 | touch_head | touch_head ✅ |
| TouchBody | SDK 标准三区 | 切 Stock1 ❌ | **touch_body** ✅ |
| TouchSpecial | SDK 标准三区 | 切 Param26 ❌ | **touch_special** ✅ |
| TouchDrag11 | 参数型 | idle | idle ✅ |
| TouchDrag15 | circle(Stock1) | 切 Stock1 | 切 Stock1 ✅ |
| TouchDrag17 | circle(ShoseOff) | 切 ShoseOff | 切 ShoseOff ✅ |
| TouchIdle1 | touch_idle1 | idle ❌ | **touch_idle1** ✅ |
| TouchIdle14 | touch_idle14 | idle ❌ | **touch_idle14** ✅ |
| TouchIdle20 | touch_idle20 | idle ❌ | **touch_idle20** ✅ |
| TouchIdle7 | **touch_idle8**（不是 7） | idle ❌ | **touch_idle8** ✅ |

```
⇒ 播对 4 / 播错 **0**
```

'''

def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in text else '\n'
    t = text.replace('\r\n', '\n')
    if '§27. 判定区点击行为对齐' in t:
        print('已存在 §27')
        return 0
    m = re.search(r'version:\s*([\d.]+)', t)
    if not m:
        print('FAIL: version 未找到')
        return 1
    old = m.group(1)
    parts = old.split('.')
    parts[-1] = str(int(parts[-1]) + 1)
    new = '.'.join(parts)
    t = t.replace('version: %s' % old, 'version: %s' % new, 1)
    t = t.rstrip('\n') + '\n' + ADD
    io.open(P, 'w', encoding='utf-8', newline='').write(t.replace('\n', nl))
    print('OK version %s -> %s；新增 §27（5 小节）' % (old, new))
    return 0


if __name__ == '__main__':
    sys.exit(main())
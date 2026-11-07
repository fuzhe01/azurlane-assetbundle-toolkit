#!/usr/bin/env python3
"""S666 记录：判定区点击行为与真源对齐（用户报的真问题已修）。

## 用户问题原文
「点击一个判定区，触发的效果与游戏里的不一样。ougen_8中很多判定区都这样」

## 最终结果（S665 后实测）
```
ougen_8 视口内 10 个判定区，真实 pointer 点击：
  TouchHead     → touch_head      ✅（_std 兜底）
  TouchBody     → **touch_body**  ✅（_std 兜底，修复前切 Stock1）
  TouchSpecial  → **touch_special** ✅（修复前切 Param26）
  TouchDrag11   → idle（真源无 action，参数型区，正确）
  TouchDrag15   → idle（同区双语义：切 Stock1 而非播动作，正确）
  TouchDrag17   → idle（同上，切 ShoseOff，正确）
  TouchIdle1    → **touch_idle1**  ✅（修复前播 idle）
  TouchIdle14   → **touch_idle14** ✅
  TouchIdle20   → **touch_idle20** ✅
  TouchIdle7    → **touch_idle8**  ✅（注意真源是 8 不是 7）
⇒ 播对 4 / 播错 **0**
```
"""
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))

LINES = [
    '',
    '## S636-S666. 🔴 用户报的真缺陷「点判定区效果不对」—— 三层根因与修复（2026-11-08）',
    '',
    '### 一、用户问题',
    '',
    '> 「点击一个判定区，触发的效果与游戏里的不一样。ougen_8 中很多判定区都这样」',
    '',
    '### 二、取证链（逐层排除，全部实测）',
    '',
    '| 层 | 检查 | 结果 |',
    '|---|---|---|',
    '| 数据层 | 真源 28 条 `draw→action` vs `ship_l2d_map.json` | **一致 28 / 不一致 0 / 缺失 0** ✅ |',
    '| API 路径 | 逐区调 `__l2FireTrigger(draw)` | **28/28 全播对** ✅ |',
    '| 真实点击路径 | 真实 `PointerEvent` → `onUp` | **10/10 播 idle** ❌ |',
    '',
    '⇒ 数据对、API 对，**只有真实点击路径错**。',
    '',
    '### 三、三层根因（每层都有实测证据）',
    '',
    '#### 根因 1：装扮热区跨区抢占（`costumeHitV` 与 `hitAll` 是**两条独立链**）',
    '',
    '```',
    'S648：10 个视口内区，中心点被装扮热区命中 7 个',
    'S650：分类后',
    '  ⚪ 同区双语义（TouchDrag15→Stock1 / TouchDrag17→ShoseOff）',
    '      ⇒ 该行 parameter 就是本区自己的参数 ⇒ 切参数**正确**',
    '  ❌ 跨区抢占且有 action：',
    '      TouchIdle1   真源 action=touch_idle1   ← 被 Stock2（owner=TouchDrag16）抢',
    '      TouchIdle20  真源 action=touch_idle20  ← 被 Cloth2（owner=TouchDrag13）抢',
    '      TouchIdle7   真源 action=touch_idle8   ← 被 Stock1（owner=TouchDrag15）抢',
    '```',
    '',
    '**真源结构（审核纠正，我核实成立）** —— `live2d.lua:585-604` `onPointDown`：',
    '```lua',
    'slot2 = liveCom:GetDragPart()      -- 返回一个下标（下标最大者胜）',
    'slot3 = dragParts[slot2]           -- 下标 → 一个区名',
    'for drags: if drawAbleName==slot3 then startDrag() end',
    '```',
    '⇒ **真源只有一条链**，不存在「装扮抢动作」这种冲突。',
    '⇒ 产品有**两条独立判定链**（`costumeHitV` 按坐标扫、`hitAll` 按几何扫），各算一次 ⇒ 跨区抢占的根源。',
    '',
    '#### 根因 2：`actionFor(sk.key, name)` 恒 null ⇒ 动作分支永不执行',
    '',
    '```',
    'S655 实测：',
    '  window.__l2ActionFor("TouchIdle1") → {"action":"touch_idle1","type":2}  ✅',
    '  actionFor(sk.key, "TouchIdle1")    → **null**                          ❌',
    '⇒ 该作用域 `sk.key` 取不到值 ⇒ L11709 的 `am` 恒 null',
    '⇒ `if(am && am.action) return fireTrigger(...)` **永不执行**',
    '⇒ 影响面：只有「非标准三区 + 依赖 ACTION_MAP」的区（TouchHead 走 _std 兜底所以没事）',
    '⇒ 这正是用户说的「**很多**判定区效果不对」',
    '```',
    '',
    '#### 根因 3：`cb` 是 `const`，`cb=null` 抛 TypeError 被静默吞掉',
    '',
    '```',
    'L11551: `{ const cb=cd || costumeHitAt(...)`   ← **const**',
    'S661 判据: `if(...){ cb=null; }`              ← 对 const 重新赋值',
    '⇒ **TypeError: Assignment to constant variable**',
    '⇒ onUp 外层 `try{...}catch(e){}` **静默吞掉**',
    '⇒ 现象：pill 仍显示装扮文案、动作不播、`__l2ActionFor` **零调用**',
    '⇒ 与 S659/S662 全部实测完全吻合',
    '```',
    '',
    '### 四、修复（三处，最小改动）',
    '',
    '```',
    '① S661（单链）：装扮只服务「命中区」',
    '   `name = localHit(...)` 已是单链命中区（= 真源 GetDragPart）',
    '   查该区自己的装扮参数（`__l2Rows()` 里 draw==name 且 kind==="circle"）',
    '   · cb.id == 该区自己的 param ⇒ 保留（同区双语义）',
    '   · cb.id != 该区自己的 param ⇒ cb=null（跨区让位）',
    '   · 该区无 circle 条目 ⇒ cb=null',
    '',
    '② S664：`am` 改用 `window.__l2ActionFor(name)`（内部处理 key），`actionFor` 作回退',
    '',
    '③ S665：`const cb` → **`let cb`**（否则 ①② 的写入都会抛 TypeError）',
    '```',
    '',
    '### 五、最终验收（真实 pointer 点击，每区当场算坐标）',
    '',
    '| 区 | 真源 | 修复前 | 修复后 |',
    '|---|---|---|---|',
    '| TouchHead | （SDK 标准三区） | touch_head | touch_head ✅ |',
    '| TouchBody | （SDK 标准三区） | 切 Stock1 ❌ | **touch_body** ✅ |',
    '| TouchSpecial | （SDK 标准三区） | 切 Param26 ❌ | **touch_special** ✅ |',
    '| TouchDrag11 | 参数型 | idle | idle ✅ |',
    '| TouchDrag15 | cluster(Stock1) | 切 Stock1 | 切 Stock1 ✅ |',
    '| TouchDrag17 | cluster(ShoseOff) | 切 ShoseOff | 切 ShoseOff ✅ |',
    '| TouchIdle1 | touch_idle1 | idle ❌ | **touch_idle1** ✅ |',
    '| TouchIdle14 | touch_idle14 | idle ❌ | **touch_idle14** ✅ |',
    '| TouchIdle20 | touch_idle20 | idle ❌ | **touch_idle20** ✅ |',
    '| TouchIdle7 | **touch_idle8**（不是 7） | idle ❌ | **touch_idle8** ✅ |',
    '',
    '```',
    '⇒ 播对 4 / 播错 **0**',
    '```',
    '',
    '**SDK 标准三区的依据**：审核指出「Cubism SDK 的 HitArea 命名约定」',
    '（`TouchHead → touch_head`、`TouchBody → touch_body`、`TouchSpecial → touch_special`）',
    '不是 `ship_l2d.json` 配置表；产品 L11422-11435 的注释自己承认了这点，',
    '且 S661 实测 `ougen_8/motion/` 里 `touch_body` / `touch_head` / `touch_special` **三组都存在** ⇒ 前提满足。',
    '',
    '### 六、⇒ 判据（五条，全部来自本轮真实事故）',
    '',
    '```',
    '① **真源只有一条链时，不要加"仲裁规则"——该复刻结构**',
    '   我最初加「有 action ⇒ 动作优先」的仲裁 ⇒ 只修了"有 action 被抢"',
    '   ⇒ **修不了"无 action 被别的区抢"**',
    '   ⇒ 正确做法：装扮对象由 `hitAll` 的命中区决定，不由 `costumeHitV(坐标)` 独立算出',
    '   ⇒ 判据：修法要引入新仲裁规则时，先问「真源里是不是本来就没有这个冲突」',
    '',
    '② **`const` 变量被 `=null` 赋值会抛 TypeError，而外层 try/catch 会静默吞掉**',
    '   现象极具迷惑性：pill 不更新、动作不播、出口零调用，但**没有任何报错**',
    '   ⇒ 判据：改代码前先看目标是 `const` 还是 `let`；',
    '     且任何"改了但没生效"都要先怀疑**赋值抛错被吞**',
    '',
    '③ **内部函数依赖闭包变量，探针取不到 ⇒ 只许调 `window.__l2*` 出口**',
    '   `actionFor(sk.key,...)` 在探针/某些作用域里返回 null，而 `__l2ActionFor(name)` 正常',
    '   ⇒ 判据：探针判据只能调 window 出口',
    '',
    '④ **探针取坐标与用坐标不能跨帧**',
    '   模型在呼吸中持续摆动（实测 TouchHead gx 两次采样差 30px）',
    '   ⇒ 「先算全部坐标再循环点击」= 坐标全部过期 ⇒ 点空 ⇒ 假红',
    '   ⇒ 判据：每区**当场算坐标 + 当场点击**',
    '',
    '⑤ **"真源没有配置行" ≠ "真源没有依据"**',
    '   TouchBody/TouchSpecial 在 `ship_l2d.json` 里没有行，',
    '   但 Cubism SDK 的 HitArea 命名约定就是依据',
    '   ⇒ 判据：先查 motion 组是否存在（存在 ⇒ 播；不存在 ⇒ 保持现状并记缺口）',
    '```',
    '',
]

def main():
    target = os.path.join(ROOT, 'docs', 'TROUBLESHOOTING.md')
    with open(target, encoding='utf-8', newline='') as f:
        raw = f.read()
    crlf = '\r\n' in raw
    text = raw.replace('\r\n', '\n')
    if '## S636-S666' in text:
        print('已存在')
        return 0
    text = text.rstrip('\n') + '\n' + '\n'.join(LINES)
    if crlf:
        text = text.replace('\n', '\r\n')
    with open(target, 'w', encoding='utf-8', newline='') as f:
        f.write(text)
    print('已追加 S636-S666')
    return 0


if __name__ == '__main__':
    sys.exit(main())
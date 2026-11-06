#!/usr/bin/env python3
"""§320：删掉 `costumeToggle` 里的 `_wdvSkipIdx.add(ix)` —— 它已变成「永久挡住」的来源。

## 依据（子代理 ebece168 的实测，证据链完整）
```
① `_wdvSkipIdx` 全代码只有 add（L2773 每帧 + L5851 点击），**无 delete / 无 clear**
   ⇒ 一旦加进去永久生效

② 三写者现状（实测：Proxy 拦 _savedParameters，带阳性对照 ix=0）
   1) 新落点 afterMotionUpdate → 走 saveParameters  → **被 _wdvSkipIdx 挡住**
   2) _wdvSkipIdx 钩子（L2652-2680）→ 把当前值还原成旧快照再存 → **主动挡**
   3) __statePinTick（L4389-4390）→ 绕过钩子直写 _savedParameters → 唯一真正生效

③ 后果（连点 4 次往返实测）
   cycle1: pill=▸off  render=**0**（画面正确）  sp=1  end=1  ⇒ 末段 sp≠render **7/7 帧**
   cycle3: 同上                                                  **8/8 帧**
   ⇒ **画面是对的，但快照被冻在 1，帧末 loadParameters 复原成 1**
   ⇒ `core.getParameterValueById()` 读回值永远是 1
   ⇒ `stateCurOn`（index.html:6490）正是用读回值判当前档位
     ⇒ 换肤后首次、或任何用读回值做初始化的路径会拿到 stale 1

④ 这个 add 原本的目的（防 idle 曲线覆写玩家值）**已被 §311 落点修复天然实现**
   实测：「从未点过装扮热区 → 写 0.7 → 快照跟随 0→0.7」
   ⇒ 它现在只制造「永久挡住」，机制冗余且有害
```

## 本改动
```
只删 `costumeToggle` 里的 `_wdvSkipIdx.add(ix)`（L5851）
保留 L2773（每帧从曲线驱动集 add）—— 那是 §303 的机制，用途不同
```

## 复测判据（用子代理入库的探针）
```
`scripts/diag/l2d_aftermotion_toggle_cycle.py`：
  cycle1/cycle3 的「末段 sp≠render」应为 **0/7、0/8**（原本是 7/7、8/8）
且 pin 仍能保住（画面 render 仍 0/1 正确交叉）
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'
N = '\r\n'

OLD = N.join([
    "          try{",
    "            const ix=core.getParameterIndex(gid);",
    "            if(ix>=0) _wdvSkipIdx.add(ix);",
    "          }catch(e){}",
])

NEW = N.join([
    "          /* 🔴 2026-11-06（§320）**删掉 `_wdvSkipIdx.add(ix)`** —— 它已变成「永久挡住」",
    "             ## 为什么删",
    "             ```",
    "             `_wdvSkipIdx` 全代码只有 add、**无 delete / 无 clear** ⇒ 一旦加进去永久生效",
    "             而 §311 落点修复（afterMotionUpdate 在 saveParameters 之前）后，",
    "             我们的值**本来就进快照** ⇒ 这个 add 原本的目的（防曲线覆写）已天然实现",
    "             实测：「从未点过装扮热区 → 写 0.7 → 快照跟随 0→0.7」",
    "             ```",
    "             ## 它现在造成什么（子代理实测，证据链完整）",
    "             ```",
    "             三写者：① 新落点（被本 add 挡住）② 本 skip 钩子（主动挡）",
    "                   ③ __statePinTick 绕过钩子直写 _savedParameters（唯一生效）",
    "             ⇒ pin 被 toggleState 收回后：② 仍在挡、③ 不再写 ⇒ **快照冻住**",
    "             连点实测 cycle1/cycle3：render=0（画面对）但 sp=1、end=1（读回值 stale）",
    "             ⇒ `stateCurOn` 用读回值判档位 ⇒ 换肤后首次会拿到 stale 1",
    "             ```",
    "             ⚠️ 保留 try 结构，防止将来插入语句时作用域出错。",
    "             ⚠️ **不要**顺手删 L~2773 那处 add（每帧从曲线驱动集加）——",
    "                那是 §303 的「曲线驱动参数不 pin」机制，用途不同。 */",
    "          try{",
    "            const ix=core.getParameterIndex(gid);",
    "            /* 原：if(ix>=0) _wdvSkipIdx.add(ix); —— §320 已删 */",
    "            void ix;",
    "          }catch(e){}",
])


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if '§320 已删' in text:
        print('⊘ 已删')
        return 0
    if OLD not in text:
        print('✗ 锚点不存在')
        return 1
    if text.count(OLD) != 1:
        print(f'✗ 锚点出现 {text.count(OLD)} 次')
        return 1
    if md5(P) != before:
        print('✗ 写前变了')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(text.replace(OLD, NEW, 1))
    print(f'✅ 已删  md5 {before} → {md5(P)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
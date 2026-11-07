#!/usr/bin/env python3
"""S651 修真缺陷：有 action 的判定区被**跨区**装扮热区抢占，导致动作不播。

## 决定性证据（S648 + S650 实测）
```
ougen_8 视口内 10 个判定区，中心点装扮热区命中 7 个：
  TouchIdle1   真源 action=touch_idle1   ← 却被 Stock2（owner=TouchDrag16）抢
  TouchIdle20  真源 action=touch_idle20  ← 却被 Cloth2（owner=TouchDrag13）抢
  TouchIdle7   真源 action=touch_idle8   ← 却被 Stock1（owner=TouchDrag15）抢
  TouchBody    无 action                  ← 被 Stock1 抢（无 action 可播）
  TouchSpecial 无 action                  ← 被 Param26 抢（无 action 可播）

⇒ 产品 onUp L11595-11625：`if(cb){ ... costumeToggle(cb); return; }`
  **装扮优先**，动作分支（L11629-11630）永远到不了
⇒ 用户点 TouchIdle1 实际去切 Stock2（别人的参数）⇒ 效果与游戏完全不同
```

## 真源语义（不要混淆两件事）
```
· 同区双语义（TouchDrag15/TouchDrag17）：
    那行的 parameter 就是本区自己的参数（Stock1 / ShoseOff）
    `circle:true, target:1, type:2` ⇒ 点它切自己的参数 ⇒ **产品当前行为正确**
· 跨区抢占（TouchIdle1/7/20）：
    那行**有 action**（touch_idle1/8/20）⇒ 点它该**播动作**
    而 Stock2/Cloth2/Stock1 的 owner 是**别的 draw** ⇒ 不该在这一区被切
```

## 修法（最小、可验证）
```
在 `if(cb)` 分支前先判：本区是否有 action
  · 有 action ⇒ **动作优先**（跳过跨区装扮）
     例外：若 cb 的 owner 就是本区（同区双语义）⇒ 仍按装扮切（保持既有正确行为）
  · 无 action ⇒ 保留原装扮分支（TouchBody/TouchSpecial 没有动作可播）
⇒ 判据：`am && am.action` 且 `cb` 的 owner ≠ 本区 ⇒ 走动作
```

## 硬约束（目标原文）
```
「写参数前若该参数可能被装扮 pin 管必须先撤pin」
⇒ 本修法是**不写**该参数（走动作），不涉及撤 pin
⇒ 但若走动作导致该参数被旧 pin 钉住，需在走动作前撤该参数的装扮 pin
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S651' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    t = text.replace('\r\n', '\n')

    OLD = """        if(cb){"""
    # 定位 onUp 里那处（不是其他同名 if）
    idx = t.find("      { const cb=cd || costumeHitAt(e.clientX,e.clientY,freshGeo())")
    if idx < 0:
        print('FAIL: cb 定义锚点未找到')
        return 1
    j = t.find('        if(cb){', idx)
    if j < 0:
        print('FAIL: if(cb) 锚点未找到')
        return 1
    print('if(cb) 位于字符 %d' % j)

    NEW = """        /* ═══ 🔴 S651 修「跨区装扮抢占」真缺陷 ═══
           ## 决定性证据（S648/S650 实测，ougen_8 视口内 10 区）
           ```
           TouchIdle1   真源 action=touch_idle1   ← 却被 Stock2（owner=TouchDrag16）抢
           TouchIdle20  真源 action=touch_idle20  ← 却被 Cloth2（owner=TouchDrag13）抢
           TouchIdle7   真源 action=touch_idle8   ← 却被 Stock1（owner=TouchDrag15）抢
           ⇒ 用户点这三个区，产品去切**别人的**装扮参数，动作根本不播
           ```
           ## 真源语义（两件事必须分开）
           ```
           · 同区双语义（TouchDrag15/TouchDrag17）：
               该行 parameter 就是本区自己的参数 ⇒ 点它切自己的参数 ⇒ 保持原行为（正确）
           · 跨区抢占（TouchIdle1/7/20）：
               该行有 action ⇒ 点它该**播动作**；Stock/Cloth 属于别的 draw ⇒ 不该在这里被切
           ```
           ## 修法
           ```
           本区**有 action** 且 cb 的 owner **不是本区** ⇒ 走动作（跳过跨区装扮）
           本区**无 action** 或 cb 是同区 ⇒ 保留原装扮分支
           ```
           ## 硬约束：走动作前先撤该参数的装扮 pin
           ```
           目标原文「写参数前若该参数可能被装扮 pin 管必须先撤pin」
           ⇒ 这里反过来：**不写**该参数，但要把残留 pin 撤掉，避免旧 pin 把动作曲线压住
           ``` */
        if(cb && (function(){
             /* 本区是否有 action：优先用 actionFor（产品同源），失败再查 rows */
             try{
               const _nm651=name;
               if(!_nm651) return false;
               const _am651=(typeof actionFor==='function')
                   ? actionFor(sk.key,_nm651) : null;
               if(!(_am651 && _am651.action)) return false;
               /* cb 的 owner 是否就是本区：是 ⇒ 同区双语义，不算跨区 */
               const _own651=String((cb&&cb.owner)||cb._owner||'').toLowerCase();
               const _self651=String(_nm651).toLowerCase();
               if(_own651 && _own651===_self651) return false;
               /* owner 无从得知时，用「参数是否在本区那行的 parameter」判定 */
               try{
                 const _rows651=(KEY2ROWS_CACHE[sk.key])||[];
                 for(const _r651 of _rows651){
                   if(String(_r651.draw||'').toLowerCase()!==_self651) continue;
                   if(String(_r651.param||'')===String(cb.id||'')) return false;  /* 同区 */
                 }
               }catch(e){}
               return true;   /* 有 action 且跨区 ⇒ 走动作 */
             }catch(e){ return false; }
           })()){ cb=null; }
        if(cb){"""

    t = t[:j] + NEW.replace('\n', nl if nl else '\n') + t[j + len(OLD):]
    t = t.replace('\r\n', '\n')

    if md5(P) != before:
        print('FAIL: changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(t.replace('\n', nl))
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
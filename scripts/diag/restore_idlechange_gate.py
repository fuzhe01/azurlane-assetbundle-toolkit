#!/usr/bin/env python3
"""S590 恢复 `_idleChange` 门槛 —— 这才是 S588 回归的真根因。

## 决定性分析
```
if(idleSet.has(g)) 在**每次播放待机组**时都为真（不只是切换时）
⇒ 去掉 `if(_idleChange)` 门槛后 ⇒ **每次播待机组都发通道 3**
⇒ `_listenerApplyFor(3)` 写 pins ⇒ 把曲线驱动的渐显钉死
⇒ WF-16 第 4/9/15 步全红（「心形被固定」老缺陷复发）

## 真源对照（重新精读 live2dpainting.lua L1287-1305）
```lua
changeIdleIndex = function(slot0, slot1)
    slot2 = false
    if slot0.idleIndex ~= slot1 and slot0._animator:GetInteger("idle") and slot3 >= 0 then
        slot0._animator:SetInteger("idle", slot1)
        slot2 = true
    end
    print("live2d 待机动作设置为 = " .. slot1)
    slot0.idleIndex = slot1
    slot0:onListenerHandle(ON_ACTION_CHANGE_IDLE, {idle=..., idle_change=slot2})
end
```
⇒ **前提：`changeIdleIndex` 本身只在「要改 idle 号」时被调用**
⇒ 而 `idle_change = slot2` 表示"这次是否真的改了"
⇒ 真源语义：**函数只在需要时调，函数内无条件发**
⇒ 映射到我们产品：`if(_idleChange)` 就是"只在需要时"的门槛 **是正确的**
⇒ **S588 去掉它 = 错**
```

## 结论
```
① `if(_idleChange)` 必须恢复（它是「只在需要时调」的等价物）
② 我在 S586 把通道 1 移出 if 是对的（每次 play 都发，加了 _groupOk）
③ 通道 3 保持在 if 内 + `if(_idleChange)` 门槛 = 完全正确（原样）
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
    if 'S590' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    t = text.replace('\r\n', '\n')

    OLD_CH3 = """            /* ═══ 🔴 S589 通道 3 放回 `if(idleSet.has(g))` 内 ═══"""
    # 找到 S589 注释块 + 它下面的 try 块，整体替换
    idx = t.find(OLD_CH3)
    if idx < 0:
        print('FAIL: S589 注释块未找到')
        return 1
    # 找该注释块结束 `*/` 后的 try 块
    end_comment = t.find('*/', idx)
    if end_comment < 0:
        print('FAIL: 注释结束未找到')
        return 1
    # 找 try{ ... }catch(e){}
    st_try = t.find('try{', end_comment)
    end_try = t.find('}catch(e){}', st_try)
    if st_try < 0 or end_try < 0:
        print('FAIL: try 块未找到')
        return 1
    old_block = t[idx:end_try + len('}catch(e){}')]
    print('替换范围长度: %d 字符' % len(old_block))

    NEW_CH3 = """            /* ═══ 🔴 S590 恢复 `if(_idleChange)` 门槛 ═══
               ## 回归根因（S588/S589 两版都错）
               ```
               `if(idleSet.has(g))` 在**每次播待机组**时都为真（不只是切换时）
               ⇒ 去掉 `if(_idleChange)` 后 ⇒ 每次播待机组都发通道 3
               ⇒ `_listenerApplyFor(3)` 写 pins ⇒ 把曲线驱动的渐显钉死
               ⇒ WF-16 第 4/9/15 步全红（「心形被固定」老缺陷复发）
               ```
               ## 真源对照（live2dpainting.lua L1287-1305 重新精读）
               ```lua
               changeIdleIndex = function(slot0, slot1)
                   slot2 = false
                   if slot0.idleIndex ~= slot1 and ... then slot2 = true end   -- ★ 只在需要时
                   ...
                   onListenerHandle(ON_ACTION_CHANGE_IDLE, {idle=..., idle_change=slot2})
               end
               ```
               ⇒ 真源：**函数只在「要改 idle 号」时被调用**，函数内无条件发
               ⇒ 映射到产品：`if(_idleChange)` 就是"只在需要时"的门槛 ⇒ **正确，必须保留**
               ## 通道 1 的处理不受影响
               ```
               S586 把通道 1 移出 if 是对的（每次 play 都发 + `_groupOk` 前提）
               ``` */
            try{
              if(_idleChange && typeof _listenerApplyFor==='function'){
                _listenerApplyFor(3, {actionName:String(g||''),
                                      idle:_idleVariantNo(g),
                                      idle_change:_idleChange,
                                      draw:'', param:null});
              }
            }catch(e){}"""

    t = t[:idx] + NEW_CH3 + t[end_try + len('}catch(e){}'):]

    if md5(P) != before:
        print('FAIL: changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(t.replace('\n', nl))
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
#!/usr/bin/env python3
"""S588 给通道 1 加 `_groupOk` 前提（真源 `uv1(...)`：动作名合法才发）。

## 真源依据（live2dpainting.lua:299-319）
```lua
if slot11 then
    if uv1(slot0, slot4, slot8) then            -- ★ 动作名合法
        slot0:onListenerHandle(ON_ACTION_PLAY, {action = slot4})   -- 发
    elseif slot13 then
        slot0:applyActiveData(slot2)            -- ★ 空触发**不发**
    end
end
```
⇒ 组不存在/名非法 ⇒ **不发通道 1**

## 本修法
```
把 `_listenerApplyFor(1, ...)` 包在 `_groupOk` 判断里：
  const _mm2=mdl&&mdl.internalModel&&mdl.internalModel.motionManager;
  const _defs2=(_mm2&&_mm2.definitions)||{};
  const _groupOk=!!(_defs2[g] && _defs2[g].length);
  if(_groupOk) _listenerApplyFor(1, ...)
⇒ 与真源 `uv1` 等价
```

## 顺带修正一处：真源通道 3 **无条件发**
```
live2dpainting.lua L1287-1305 changeIdleIndex：
    slot2=false
    if idleIndex ~= slot1 and ... then SetInteger(...); slot2=true end
    ...
    onListenerHandle(ON_ACTION_CHANGE_IDLE, {idle=idleIndex, idle_change=slot2})
⇒ **无条件发**，`idle_change` 只是**携带字段**，不是发送门槛
⇒ 产品原来是 `if(_idleChange) _listenerApplyFor(3, ...)` ⇒ 少了 idle_change=false 那一档
⇒ 但 `_listenerApplyFor` 不读 idle_change ⇒ 影响有限
⇒ 为与真源一致：改成**无条件发通道 3**（在 if(idleSet.has(g)) 内）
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
    if 'S588' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    t = text.replace('\r\n', '\n')

    OLD = """        try{
          if(typeof _listenerApplyFor==='function'){
            _listenerApplyFor(1, {actionName:String(g||''),
                                  idle:_idleVariantNo(g),
                                  draw:'', param:null});
          }
        }catch(e){}"""
    NEW = """        try{
          /* ═══ 🔴 S588 加 `_groupOk` 前提（真源 `uv1(...)`：动作名合法才发）═══
             ## 真源（live2dpainting.lua:299-319）
             ```lua
             if slot11 then
                 if uv1(slot0, slot4, slot8) then
                     slot0:onListenerHandle(ON_ACTION_PLAY, {action = slot4})   -- 发
                 elseif slot13 then
                     slot0:applyActiveData(slot2)                              -- ★ 不发
                 end
             end
             ```
             ⇒ 组不存在/名非法 ⇒ **不发通道 1**
             ## 为什么不能"无条件发"
             ```
             play() 在组不存在时会静默 return false（vendor 行为）
             ⇒ 若那时已发通道 1 ⇒ listener 写入一个**不会播放**的动作
             ⇒ 与真源不符（真源先验 uv1 再发）
             ```
             ## 时序（已核实）
             `mm.startMotion` 在 L4186，本段在 L4348 ⇒ **在 startMotion 之后** ✅
             真源也是「触发成功（已 applyActiveData）」之后才 onListenerHandle。 */
          if(typeof _listenerApplyFor==='function'){
            const _mm2=(mdl&&mdl.internalModel&&mdl.internalModel.motionManager)||null;
            const _defs2=(_mm2&&_mm2.definitions)||{};
            const _ok588=!!(_defs2[g] && _defs2[g].length);
            try{ window.__l2Ch1Dbg={group:String(g||''), ok:_ok588,
                                    defsN:Object.keys(_defs2).length}; }catch(e){}
            if(_ok588){
              _listenerApplyFor(1, {actionName:String(g||''),
                                    idle:_idleVariantNo(g),
                                    draw:'', param:null});
            }
          }
        }catch(e){ try{ window.__l2Ch1Err=String(e).slice(0,120); }catch(e2){} }"""

    if OLD not in t:
        print('FAIL: ch1 anchor not found')
        return 1
    t = t.replace(OLD, NEW, 1)

    # 通道 3 改无条件发（真源 changeIdleIndex 是无条件 onListenerHandle）
    OLD2 = """            try{
              if(_idleChange && typeof _listenerApplyFor==='function'){
                _listenerApplyFor(3, {actionName:String(g||''),
                                      idle:_idleVariantNo(g),
                                      draw:'', param:null});
              }
            }catch(e){}"""
    NEW2 = """            /* S588 通道 3 **无条件发**（真源 changeIdleIndex 是无条件 onListenerHandle，
               `idle_change` 只是携带字段、不是发送门槛） */
            try{
              if(typeof _listenerApplyFor==='function'){
                _listenerApplyFor(3, {actionName:String(g||''),
                                      idle:_idleVariantNo(g),
                                      idle_change:_idleChange,
                                      draw:'', param:null});
              }
            }catch(e){}"""
    if OLD2 in t:
        t = t.replace(OLD2, NEW2, 1)
    else:
        print('WARN: ch3 anchor not found')

    if md5(P) != before:
        print('FAIL: changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(t.replace('\n', nl))
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
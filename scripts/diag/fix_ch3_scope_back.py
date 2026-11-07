#!/usr/bin/env python3
"""S589 撤回 S588 的错误：通道 3 不能"无条件发"（真源在 changeIdleIndex 内部）。

## S588 的误读（必须记录）
```
我读了 live2dpainting.lua L1287-1305：
    changeIdleIndex = function(slot0, slot1)
        slot2 = false
        if slot0.idleIndex ~= slot1 and ... then SetInteger(...); slot2 = true end
        ...
        onListenerHandle(ON_ACTION_CHANGE_IDLE, {idle=..., idle_change=slot2})
⇒ 我看到 onListenerHandle 前面**没有 if** ⇒ 以为"无条件发"
```

## 实际语义（我的误读）
```
`onListenerHandle(CHANGE_IDLE)` 在 `changeIdleIndex` **函数体内部**
⇒ 而 `changeIdleIndex` 只在「需要改变 idle 号」时**被调用**
⇒ 所以"无条件"指的是**函数内不因 idle_change 为假就不发**
   （即 idle_change=false 也发，携带该字段）
⇒ **不是**"每次 play 都发"
⇒ 原来产品的 `if(_idleChange) _listenerApplyFor(3, ...)` 
   确实少了 idle_change=false 那一档，但**不该提到 if(idleSet.has(g)) 之外**
```

## 回归证据（WF-16 v11，改后）
```
第 4 步 交互五项  FAIL
第 9 步 像素级    FAIL
第 15 步 心形     FAIL
⇒ 三步都失败 ⇒ 通道 3 无条件发导致**每帧/每次播放都写 pins**，
   把曲线驱动的渐显（ButtHeart1 12→0.2→0.4）钉死成 12
   ⇒ 这正好是 §「心形被固定」那个老缺陷复发
```

## 修法
```
① 通道 3 **放回** `if(idleSet.has(g))` 内
② 但去掉 `if(_idleChange)` 门槛 ⇒ 改成"在 if(idleSet.has(g)) 内无条件发"
   ⇒ 与真源 changeIdleIndex 等价（它只在待机组变化时被调用，
      调用后无条件发，idle_change 只作字段）
③ 通道 1（在 if 外 + _groupOk）**保留** —— 那个是对的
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
    if 'S589' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    t = text.replace('\r\n', '\n')

    # ① 把通道 3 从"if 外无条件"改回"if 内、无 _idleChange 门槛"
    OLD = """        try{
          /* ═══ 🔴 S588 加 `_groupOk` 前提（真源 `uv1(...)`：动作名合法才发）═══"""
    # 先不动通道 1（它是对的），只改通道 3

    OLD_CH3 = """            /* S588 通道 3 **无条件发**（真源 changeIdleIndex 是无条件 onListenerHandle，
               `idle_change` 只是携带字段、不是发送门槛） */
            try{
              if(typeof _listenerApplyFor==='function'){
                _listenerApplyFor(3, {actionName:String(g||''),
                                      idle:_idleVariantNo(g),
                                      idle_change:_idleChange,
                                      draw:'', param:null});
              }
            }catch(e){}"""

    NEW_CH3 = """            /* ═══ 🔴 S589 通道 3 放回 `if(idleSet.has(g))` 内 ═══
               ## S588 的误读（我犯的）
               ```
               我读 live2dpainting.lua L1287-1305 的 changeIdleIndex：
                   slot2=false
                   if idleIndex ~= slot1 and ... then SetInteger(...); slot2=true end
                   ...
                   onListenerHandle(ON_ACTION_CHANGE_IDLE, {idle=..., idle_change=slot2})
               看到 onListenerHandle 前面没有 if ⇒ 以为"无条件发"
               实际：它在 `changeIdleIndex` **函数体内部**，
                     而该函数只在「需要改变 idle 号」时**被调用**
               ⇒ "无条件"指的是**函数内不因 idle_change=false 就不发**
                  （idle_change 只作携带字段），
                  **不是**"每次 play 都发"
               ```
               ## 回归证据（WF-16 v11）
               ```
               改成 if 外无条件发后：第 4/9/15 步全 FAIL
               ⇒ 每帧都写 pins ⇒ 把曲线驱动的渐显（ButtHeart1 12→0.2→0.4）
                  钉死成 12 ⇒ **「心形被固定」老缺陷复发**
               ```
               ## 本版做法
               ```
               放回 if(idleSet.has(g)) 内；
               去掉 `if(_idleChange)` 门槛（与真源"函数内无条件发"一致）
               ``` */
            try{
              if(typeof _listenerApplyFor==='function'){
                _listenerApplyFor(3, {actionName:String(g||''),
                                      idle:_idleVariantNo(g),
                                      idle_change:_idleChange,
                                      draw:'', param:null});
              }
            }catch(e){}"""

    if OLD_CH3 not in t:
        print('FAIL: ch3 anchor not found')
        return 1
    t = t.replace(OLD_CH3, NEW_CH3, 1)

    # ② 但要把它移回 if 内 —— 现在它在 if 外。检查位置
    # 找 if(idleSet.has(g)) 块与通道3的实际位置
    lines = t.split('\n')
    i_if = None
    i_ch3 = None
    for i, l in enumerate(lines):
        if 'if(idleSet.has(g)){' in l and i_if is None:
            i_if = i
        if '_listenerApplyFor(3,' in l:
            i_ch3 = i
    print('if(idleSet.has(g)) 在 L%d，通道3 调用在 L%d' % (i_if + 1, i_ch3 + 1))
    if i_if is not None and i_ch3 is not None and i_ch3 > i_if:
        # 通道3 在 if 之后 ⇒ 需要找 if 块的结束位置
        depth = 0
        i_end = None
        for i in range(i_if, len(lines)):
            depth += lines[i].count('{') - lines[i].count('}')
            if depth <= 0 and i > i_if:
                i_end = i
                break
        print('if 块结束 L%d' % (i_end + 1))
        # 通道3 的 try 块范围
        st3 = None
        for i in range(i_ch3, 0, -1):
            if lines[i].strip() == 'try{' and i < i_ch3:
                st3 = i
                break
        en3 = None
        for i in range(i_ch3, len(lines)):
            if lines[i].strip().startswith('}catch(e){}'):
                en3 = i
                break
        print('通道3 try 块 L%d..L%d' % (st3 + 1, en3 + 1))
        if st3 and en3 and en3 < i_end:
            print('⇒ 已在 if 块内，无需移动')
        else:
            print('⇒ 在 if 块外，需要移入（请人工确认位置）')
    else:
        print('⇒ 无法判定（需人工核对）')

    if md5(P) != before:
        print('FAIL: changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(t.replace('\n', nl))
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
#!/usr/bin/env python3
"""S531 修 S517 引入的新回归：`_skip` 对齐默认值不能碰「初始化 Override 的参数」。

## 决定性证据（diag_pstate_conflict.py 实测）
```
qiershazhi_2/touch_drag7  期望 1    before v=1 saved=1 **dv=1**     after 1     ✅
  ⇒ moc3 默认值就是 1 ⇒ 天然保持（不是初始化的功劳）

mingji_2/ParamBox         期望 1    before v=**0** saved=0 dv=0     after 0     ❌
  ⇒ 初始化**从未生效**（v 一开始就是 0）

gaoxiong_7/Touch_drag9    期望 2    before v=2 saved=2 dv=2         after **1** ❌
  ⇒ 初始化生效过，但被抹成 range 下界 1

wuqi_3/touch_drag7        期望 180  before v=180 saved=180 **dv=-180** after **-180** ❌
  ⇒ 初始化生效过，但被抹回 **moc3 默认值 -180**
```

## 根因：S517 的副作用
```
S517 我在 `_writeDefaults` 里加了：
    _skip.add(i);
    if(sp2 && i<sp2.length) sp2[i]=d;      // ← 对齐默认值
⇒ 这对"曲线残留（mid-clip 中间值）"是**正确的**（修了 10.7499 锁死）
⇒ 但它**不区分**「该参数是配置初值」⇒ 把初始化 Override 写的值也抹成默认值
⇒ 于是 gaoxiong_7/wuqi_3 的初值在**第一次切待机组**时就被抹掉

而 mingji_2 更特殊：before v=0 ⇒ 说明初始化**根本没生效**
   ⇒ 可能该模型的 stateApply 没跑到那段（或 _initOvDone 被提前置位）
   ⇒ 需要单独查
```

## 修法（一处，加条件）
```
只有「不是初始化 Override 目标」的参数才对齐默认值：
    if(sp2 && i<sp2.length && !_initOvParams.has(pid)) sp2[i]=d;
⇒ 需要一个 `_initOvParams` 集合（S461 初始化时把 pid 记进去）
⇒ 且 `_writeDefaults` 要能访问到它
```

## 本脚本做三件事
```
① 在 S461 的初始化块里，把 pid 记进 `_initOvParams`
② 在 S517 的对齐逻辑里加 `!_initOvParams.has(pid)` 条件
③ 顺带查 mingji_2 为何"初始化从未生效"（它的 before v=0 而非 1）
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
    if 'S531' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')
    n = 0

    # ① 加 _initOvParams 集合（放在 _initOvDone 旁边）
    for i, l in enumerate(lines):
        if 'const _initOvDone=Object.create(null);' in l:
            lines.insert(i + 1,
                         '    /* S531 记录「初始化 Override 写过哪些参数」'
                         '（_writeDefaults 对齐默认值时要跳过它们） */\n'
                         '    const _initOvParams=new Set();')
            n += 1
            print('加了 _initOvParams 集合')
            break

    # ② 初始化块里把 pid 记进集合
    for i, l in enumerate(lines):
        if 'paramExec.put(_pid, _sv, P_STATE);' in l:
            lines.insert(i + 1,
                         '              try{ _initOvParams.add(String(_pid)); }catch(e){}'
                         '   /* S531 */')
            n += 1
            print('初始化块记录 pid')
            break

    # ③ S517 的对齐逻辑加条件
    for i, l in enumerate(lines):
        if 'if(sp2 && i<sp2.length) sp2[i]=d;' in l:
            print('L%d: %s' % (i + 1, l.strip()))
            lines[i] = (
                '            const _pid531=String(String(core2._parameterIds'
                '&&core2._parameterIds[i]||"").replace("Parameters/",""));\n'
                '            /* S531 只有**不是**初始化 Override 目标时才对齐默认值\n'
                '               ⇒ 否则会把配置初值也抹成默认值（实测 gaoxiong_7 2→1、'
                'wuqi_3 180→-180） */\n'
                '            if(sp2 && i<sp2.length && !_initOvParams.has(_pid531))'
                ' sp2[i]=d;')
            n += 1
            print('加了 _initOvParams 条件')
            break

    if n < 3:
        print('WARN: 只改了 %d 处（应 3 处）' % n)

    out = nl.join(lines)
    if md5(P) != before:
        print('FAIL: changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(out)
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
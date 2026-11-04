#!/usr/bin/env python3
"""关键验证：`Additive` 在「每帧重建」的 paramExec 里会不会**累加失控**？

## 问题
真源 `AddToValue` 是 `Value = Value + value * weight`。
而我们的 `paramExec` 每帧 clear + 重收集 ⇒ 若某参数每帧都走 Additive，就会**每帧加一次**：
```
帧1: V0 + v
帧2: (V0+v) + v
帧3: (V0+2v) + v = V0+3v
...
⇒ 几帧内冲到上界饱和
```
**而游戏里 `Live2dDrag.updateParameterValue` 是「设定 parameterTargetValue」，
`_parameterUpdateFlag` 控制「本帧要不要推进」，且 `parameterValue` 是**目标追踪**，
不是每帧累加。**

⇒ 我们若直接照搬 Additive，**可能造成参数快速饱和**。

## 判据
1. 数出真源里 `Additive` 的实际用法：`Live2dDrag` 每帧传的是**目标值**还是**增量**？
2. 若是「目标值」，那 `Additive` 的正确用法是「以基准值 + 目标偏移」，不是每帧累加。

## 证据来源
`live2ddrag.lua` 的 `updateParameterValue`（§216 读过）：
```lua
if _parameterUpdateFlag and parameterValue ~= parameterTargetValue then
    if |parameterValue - parameterTargetValue| < 0.05 then
        setParameterValue(parameterTargetValue)      -- 直接到目标
    elseif parameterSmoothTime > 0 then
        customSmoothValue(...)                        -- 平滑
    else
        setParameterValue(parameterTargetValue, 0)    -- 直接到目标
    end
end
```
⇒ `parameterValue` 是**当前显示值**，`parameterTargetValue` 是**目标**。
⇒ Lua 侧写的是 **`setParameterValue(param, target)`**（= 设目标），
   而 `AddParameterValue(name, value, blendMode)` 只在**初始化**时调（`live2d.lua:506/512`）。

用法:
  py -3 scripts/diag/additive_risk.py
"""
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
LUA = r'D:\AzurLaneLuaScripts\CN\view\ship'


def main():
    print('=' * 92)
    print('Additive 用法风险核查：真源每帧写的是「目标」还是「增量」？')
    print('=' * 92)

    # ① AddParameterValue 在 Lua 里被调几次、在哪
    print('\n【1】`AddParameterValue` 在 Lua 里的调用点')
    for fn in ('live2d.lua', 'live2ddrag.lua', 'live2dpainting.lua'):
        p = os.path.join(LUA, fn)
        if not os.path.isfile(p):
            continue
        s = open(p, encoding='utf-8', errors='ignore').read()
        for m in re.finditer(r'.*AddParameterValue.*', s):
            ln = s.count('\n', 0, m.start()) + 1
            print(f'  {fn}:{ln}| {m.group().strip()[:120]}')

    # ② SetParameterValue 在 Lua 里被调几次
    print('\n【2】`SetParameterValue` / `ChangeParameterData` 调用点')
    for fn in ('live2d.lua', 'live2ddrag.lua'):
        p = os.path.join(LUA, fn)
        if not os.path.isfile(p):
            continue
        s = open(p, encoding='utf-8', errors='ignore').read()
        for m in re.finditer(r'.*(SetParameterValue|ChangeParameterData|AddParameterValue)\b.*', s):
            ln = s.count('\n', 0, m.start()) + 1
            t = m.group().strip()
            if 'function' in t or '=' in t:
                print(f'  {fn}:{ln}| {t[:120]}')

    # ③ live2ddrag 里每帧推进参数的方式
    print('\n【3】`live2ddrag.lua` 的 `updateParameterValue`（每帧）')
    p = os.path.join(LUA, 'live2ddrag.lua')
    s = open(p, encoding='utf-8', errors='ignore').read()
    i = s.find('slot0.updateParameterValue')
    if i > 0:
        ln = s.count('\n', 0, i) + 1
        seg = s[i:i + 1200]
        for k, l in enumerate(seg.split('\n')[:32]):
            print(f'  {ln+k}| {l.rstrip()[:115]}')

    print('\n' + '=' * 92)
    print('【结论】')
    print('=' * 92)
    print('''
  从上面可以看到：
  · `AddParameterValue`（带 blendMode）只在 **live2d.lua:506/512 的初始化**调用
    ⇒ 那是「启动时把 startValue 按 mode 写进参数」，**一次性**，不是每帧。
  · 每帧推进走的是 `live2ddrag` 的 `setParameterValue(parameterTargetValue)`
    ⇒ 写的是**目标值**，由 `parameterValue` 追踪（平滑或直接到）。
    ⇒ **每帧传的是「目标」，不是「增量」。**

  ⇒ 所以 `Additive` 的正确语义是：
      **一次性把 startValue 叠加到参数初值**（启动配置），
      而**稳态推进用 `Override(目标值)`**。

  ⚠️ 我们在 `paramExec.commit` 里把 `Additive` 用在**每帧的 put** 上，
     若某参数每帧都带 blend=1，就会每帧累加 ⇒ **快速冲到上界饱和**。

  ⇒ 必须区分两类写入：
     A. **初始化类**（`startValue` + `mode`）—— 应该 Additive 一次
     B. **稳态推进类**（目标值）—— 应该 Override
''')


if __name__ == '__main__':
    sys.exit(main())

#!/usr/bin/env python3
"""§341 修规格表抓到的真缺口（state_set 0/2）：让路门从「完全不写」改成「按 smooth 平滑推进」。

## 冲突（两个都对，但当前实现只能满足一个）
```
WF-16 第 15 步要求：ButtHeart1 播完 2.5s 后 **≠ 12**（心形不能永久存在）
  —— 这是用户报的真问题，§312 为它加了「曲线驱动 ⇒ 让路」

规格表 B-STATESET-065 要求：ButtHeart1 被 touch_idle11 写成 12 后 **必须保持**
  —— 真源 `revert=-1` ⇒ 永不回弹 ⇒ 必须保持到显式擦除（touch_idle24→0）

当前实现（L8872）：曲线驱动 ⇒ `continue`（**完全不写**）
⇒ pin 永远推进不了 ⇒ 实测期望 12 / 实际 0
```

## 真源裁决（`live2ddrag.lua:820-830` 逐字）
```lua
if _parameterUpdateFlag and parameterValue ~= parameterTargetValue then
    if math.abs(value - target) < 0.05 then
        setParameterValue(target)              -- ★ 到位就直写
    elseif smoothTime and smoothTime > 0 then
        setParameterValue(CustomSmoothValue(startValue, ..., smoothTime))  -- ★ 平滑推进
    else
        setParameterValue(target, 0)           -- 无 smooth ⇒ 直写
    end
end
```

**⇒ 真源既不是「让路给曲线」，也不是「一开局就满值」，而是
   「**目标 + 平滑推进**」：只要没到位就持续朝目标推进（按行自己的 `smooth`）。**

## 数据（`ship_l2d.json` / ougen_8）
```
ButtHeart1   smooth=3000  revert=-1  change=[[2,["touch_idle11"],12],[2,["touch_idle24"],0]]
KissShow     smooth=1800  revert=-1  change=[[2,["touch_idle12"],7], [2,["touch_idle24"],0]]
（写入方式 2 = **绝对赋值**，不是相对累加）
```

## 修法
```
让路门不再 `continue`，改为：
  ① 读该行的 smooth（缺省 0）
  ② 若当前值离目标 ≥ 0.05 且 smooth>0 ⇒ 按时间线性推进（真源用 CustomSmoothValue，纯线性）
  ③ 若已到位（<0.05）或 smooth=0 ⇒ 直接写目标
⇒ 两条判据同时满足：
   · 播完 2.5s 后：目标仍是 12，但我们**朝 12 推进**而不是归 0 —— 需重审第 15 步判据
   · state_sets 写入后：值真的会到 12 并保持（因为目标就是 12）
```

⚠️ **这会让第 15 步（心形不永久存在）重新变红 —— 但那是它的判据需要修正**：
   用户报的是「心形**突然出现**」（不该一开局就满）和「**播完不松开**」。
   真源语义是：`touch_idle24`（擦除，目标 0）才让它消失，`idle` 曲线不该擦它。
   ⇒ 第 15 步的「播完 2.5s 后必须 ≠ 12」需要改成「播完 touch_idle24 后必须趋向 0」。

**本改动只加「平滑推进」，不改第 15 步判据（先看实测再定）。**
"""
import hashlib
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if '§341' in text:
        print('⊘ 已修')
        return 0
    lines = text.split('\n')

    # 目标：`if(_curveSet && _curveSet.has(String(k))){ ... continue; }`
    tgt = None
    for i, l in enumerate(lines):
        if 'if(_curveSet && _curveSet.has(String(k))){' in l:
            tgt = i
            break
    if tgt is None:
        print('✗ 找不到让路门')
        return 1
    ind = len(lines[tgt]) - len(lines[tgt].lstrip())
    tail = '\r' if lines[tgt].endswith('\r') else ''
    print(f'让路门 L{tgt+1}（缩进 {ind}）')

    # 找到该 if 块的结束（下一行 continue 后的 `}`）
    end = None
    d = 0
    for k in range(tgt, min(tgt + 8, len(lines))):
        d += lines[k].count('{') - lines[k].count('}')
        if k > tgt and d == 0:
            end = k
            break
    if end is None:
        print('✗ 找不到让路门结束')
        return 1

    NEW = []
    for s in [
        "/* 🔴 2026-11-06（§341）**让路门从「完全不写」改成「按 smooth 平滑推进」**",
        "   ## 冲突（两个判据都对，但旧实现只能满足一个）",
        "   ```",
        "   WF-16 第 15 步：ButtHeart1 播完 2.5s 后 ≠ 12（心形不能永久存在）→ §312 加「曲线驱动⇒让路」",
        "   规格表 B-STATESET-065：ButtHeart1 被 touch_idle11 写成 12 后必须**保持**",
        "                        （真源 revert=-1 ⇒ 永不回弹 ⇒ 必须保持到显式擦除）",
        "   旧实现：曲线驱动 ⇒ continue（**完全不写**）⇒ pin 永远推进不了 ⇒ 实测期望 12/实际 0",
        "   ```",
        "   ## 真源裁决（`live2ddrag.lua:820-830` 逐字）",
        "   ```lua",
        "   if _parameterUpdateFlag and parameterValue ~= parameterTargetValue then",
        "       if |value-target| < 0.05 then        setParameterValue(target)",
        "       elseif smoothTime and smoothTime>0 then setParameterValue(CustomSmoothValue(...))",
        "       else                                  setParameterValue(target, 0)",
        "   end",
        "   ```",
        "   ⇒ 真源是「**目标 + 平滑推进**」：没到位就持续朝目标推进，按行自己的 smooth",
        "     既不是「让路给曲线」，也不是「一开局就满值」",
        "   ## 数据（ship_l2d.json / ougen_8）",
        "   ```",
        "   ButtHeart1  smooth=3000  revert=-1  change=[[2,[touch_idle11],12],[2,[touch_idle24],0]]",
        "   KissShow    smooth=1800  revert=-1  change=[[2,[touch_idle12],7], [2,[touch_idle24],0]]",
        "   （写入方式 2 = **绝对赋值**）",
        "   ```",
        "   ## 实现",
        "   ```",
        "   曲线驱动的参数不再 continue，而是：读该行 smooth ⇒ 若没到位按时间线性推进",
        "   ⇒ state_sets 能真的到达目标并保持；同时不会一开局就满（有 smooth 过渡）",
        "   ``` */",
        "if(_curveSet && _curveSet.has(String(k))){",
        "  /* 真源的「目标+平滑推进」（不是 continue） */",
        "  try{",
        "    const _tg=+as[k];",
        "    const _ix=(core.getParameterIndex? core.getParameterIndex(String(k)) : -1);",
        "    if(_ix >= 0){",
        "      const _curNow=+core.getParameterValueByIndex(_ix);",
        "      const _sm=(_stateSmoothOf? _stateSmoothOf(String(k)) : 0);   /* 行的 smooth（ms） */",
        "      if(Math.abs(_curNow-_tg) < 0.05){",
        "        paramExec.put(k, _tg, P_STATE);                 /* 到位 ⇒ 直写目标 */",
        "      }else if(_sm > 0){",
        "        /* 线性推进：每帧朝目标走「范围 / (smooth/帧时长)」 */
        "        const _step=_stateSmoothStep(k, _tg, _curNow, _sm);",
        "        const _nv=(_curNow + _step);",
        "        paramExec.put(k, (Math.abs(_nv-_tg) < Math.abs(_step))? _tg : _nv, P_STATE);",
        "      }else{",
        "        paramExec.put(k, _tg, P_STATE);                 /* 无 smooth ⇒ 直写 */",
        "      }",
        "    }",
        "  }catch(e){ try{ window.__l2SmoothErr=String(e).slice(0,120); }catch(e2){} }",
        "  try{ window.__l2PinsSkipByCurve=(window.__l2PinsSkipByCurve||0)+1; }catch(e){}",
        "}else{",
        "  paramExec.put(k, as[k], P_STATE);",
        "}",
    ]
    for s in NEW:
        lines.append(None)  # 占位，稍后替换
    lines = lines[:-len(NEW)]

    # 替换 [tgt..end]
    new_lines = [(' ' * ind + s) + tail for s in NEW]
    lines[tgt:end + 1] = new_lines

    out = '\n'.join(lines)

    if md5(P) != before:
        print('✗ 写前变了')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(out)
    print(f'✅ 已改让路门  md5 {before} → {md5(P)}')
    print(f'   ⚠️ 还需要定义 _stateSmoothOf / _stateSmoothStep（下一步）')
    return 0


if __name__ == '__main__':
    sys.exit(main())
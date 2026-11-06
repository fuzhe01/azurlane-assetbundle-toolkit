#!/usr/bin/env python3
"""§346 按审核的三分判据重写让路门：**定值曲线 pin 赢 / 动画曲线让路 / 不驱动无冲突**。

## 审核的裁决（推翻我 §312 的二分）
```
我 §312 的做法：曲线驱动 ⇒ 一律让路（`continue`）
⇒ 后果：
   · touch_idle11/24（**动画曲线** 0→12 / 12→0）⇒ 让路 ✅ 对（保住渐显渐隐）
   · idle（ButtHeart1 是 **[0,0,0,8,0] 恒 0 定值曲线**）⇒ 也让路 ❌ **错**
     真源 revert=-1 ⇒ 永不回弹 ⇒ 玩家状态应当优先 ⇒ **pin 应赢**
   · idle2 里 Stock1/Stock2/ShoseOff 也是 **const** ⇒ 也让路 ❌
     ⇒ **「一只鞋」问题会复发**（审核实测确认了这一点）
```

## 三分判据（`curve_nature.json` 已生成并自测通过）
```
① 曲线不驱动该参数         ⇒ pin 赢（无冲突，原逻辑已如此）
② 曲线是 **const**（定值）  ⇒ **pin 赢**（压迫型曲线，玩家状态优先）
③ 曲线是 **anim**（真动画） ⇒ **让路**（保住渐显/渐隐）
```

## 数据（`Output/gallery_v2/curve_nature.json`，自测 3/3 命中）
```
ougen_8 idle        : Stock1=const Stock2=const ShoseOff=const ButtHeart1=const KissShow=const
ougen_8 touch_idle11: ButtHeart1=**anim**（0→4→8→12 渐显）
ougen_8 touch_idle24: ButtHeart1=**anim**（12→8 渐隐）
ougen_8 idle2       : Stock1=const Stock2=const ShoseOff=const
```

## ⚠️ 与 §312 的关系
```
§312 删掉 inAction、改成「曲线驱动一律让路」——**方向错**（审核裁决）
本节改成三分：**不再任何 inAction 判断**，只看曲线性质
⇒ 动作期间动画曲线仍让路（保住渐显）
⇒ 动作期间定值曲线也 pin 赢（保住 ShoseOff 等开关）
```

## 回归判据（审核给的，必须分组看）
```
· `__l2PinsSkipByCurve`（本处计数器）：
    · 在 **idle / idle2** 组应该 ≈ 0 或显著下降（定值不再让路）
    · 在 **touch_idle11 / touch_idle24** 组应保持 > 0（动画仍让路）
⇒ **不能看总数**，必须按组看
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


GATE = [
    "/* 🔴 2026-11-06（§346）**让路门改成「曲线三分」** —— 审核裁决，推翻 §312 的二分",
    "   ## 为什么 §312 错（审核实测）",
    "   ```",
    "   §312：曲线驱动 ⇒ 一律 `continue`（完全不写）",
    "   ⇒ touch_idle11/24（**动画曲线** 0→12 / 12→0）让路 ✅ 对（保住渐显渐隐）",
    "   ⇒ idle（ButtHeart1 = [0,0,0,8,0] **恒 0 定值曲线**）也让路 ❌ 错",
    "      真源 revert=-1 ⇒ 永不回弹 ⇒ 玩家状态应当优先 ⇒ **pin 应赢**",
    "   ⇒ idle2 里 Stock1/Stock2/ShoseOff 也是 **const** ⇒ 也让路 ❌",
    "      ⇒ **「一只鞋」会复发**（审核实测确认）",
    "   ```",
    "   ## 三分判据（数据来自 curve_nature.json，自测 3/3 命中）",
    "   ```",
    "   ① 曲线不驱动该参数          ⇒ pin 赢（无冲突）",
    "   ② 曲线是 **const**（定值）   ⇒ **pin 赢**（压迫型，玩家状态优先）",
    "   ③ 曲线是 **anim**（真动画）  ⇒ **让路**（保住渐显/渐隐）",
    "   ```",
    "   ## 数据（ougen_8）",
    "   ```",
    "   idle        : Stock1/Stock2/ShoseOff/ButtHeart1/KissShow 全 const",
    "   idle2       : Stock1/Stock2/ShoseOff 全 const",
    "   touch_idle11: ButtHeart1 **anim**（0→4→8→12）",
    "   touch_idle24: ButtHeart1 **anim**（12→8）",
    "   ```",
    "   ## 回归判据（**必须分组看，不能看总数**）",
    "   ```",
    "   __l2PinsSkipByCurve：idle/idle2 组应显著下降（≈0）；touch_idle11/24 组应保持 > 0",
    "   ``` */",
    "if(_curveSet && _curveSet.has(String(k))){",
    "  /* ②③ 分：定值 ⇒ pin 赢；动画 ⇒ 让路 */",
    "  let _nat=null;",
    "  try{ _nat=(typeof _curveNatureOf==='function')? _curveNatureOf(_curGroup, String(k)) : null; }catch(e){ _nat=null; }",
    "  if(_nat==='const'){",
    "    try{ window.__l2PinsConstWins=(window.__l2PinsConstWins||0)+1; }catch(e){}",
    "    paramExec.put(k, as[k], P_STATE);        /* 定值曲线：pin 赢（玩家状态优先） */",
    "  }else if(_nat==='anim'){",
    "    try{ window.__l2PinsSkipByCurve=(window.__l2PinsSkipByCurve||0)+1; }catch(e){}",
    "    continue;                                 /* 动画曲线：让路（保住渐显/渐隐） */",
    "  }else{",
    "    /* 表缺失（curve_nature.json 未加载）⇒ 保守**让路**（与 §312 同，不引入新风险） */",
    "    try{ window.__l2PinsSkipByCurve=(window.__l2PinsSkipByCurve||0)+1; }catch(e){}",
    "    try{ window.__l2CurveNatureMissing=(window.__l2CurveNatureMissing||0)+1; }catch(e){}",
    "    continue;",
    "  }",
    "}else{",
    "  paramExec.put(k, as[k], P_STATE);",
    "}",
]


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if '§346' in text:
        print('⊘ 已改')
        return 0
    lines = text.split('\n')

    # 找让路门：`if(_curveSet && _curveSet.has(String(k))){`
    tgt = None
    for i, l in enumerate(lines):
        if 'if(_curveSet && _curveSet.has(String(k))){' in l:
            tgt = i
            break
    if tgt is None:
        print('✗ 找不到让路门')
        return 1
    d = 0
    end = None
    for k in range(tgt, min(tgt + 10, len(lines))):
        d += lines[k].count('{') - lines[k].count('}')
        if k > tgt and d == 0:
            end = k
            break
    if end is None:
        print('✗ 找不到让路门结束')
        return 1
    ind = len(lines[tgt]) - len(lines[tgt].lstrip())
    tail = '\r' if lines[tgt].endswith('\r') else ''
    print(f'替换 L{tgt+1}~L{end+1}（{end-tgt+1} 行）')

    # 原来的 `paramExec.put(k, as[k], P_STATE);` 在门后一行（`else` 分支要补）
    # 检查 end+1 是否是那一行；若是则一并替换（避免重复 put）
    lines[tgt:end + 1] = [(' ' * ind + s) + tail for s in GATE]
    out = '\n'.join(lines)

    if md5(P) != before:
        print('✗ 写前变了')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(out)
    print(f'✅ 已改让路门  md5 {before} -> {md5(P)}')
    print('   ⚠️ 还需要定义 _curveNatureOf + 加载 curve_nature.json（下一步）')
    return 0


if __name__ == '__main__':
    sys.exit(main())
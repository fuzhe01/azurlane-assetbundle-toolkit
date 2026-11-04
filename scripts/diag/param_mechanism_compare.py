#!/usr/bin/env python3
"""对比：游戏的参数叠加机制 vs 我们的实现。

## 游戏的真源（本轮反汇编证死）

### 数据流
```
Live2dDrag 的 updateParameterValue
  → 算出 value / blendMode
  → liveCom:AddParameterValue(name, value, blendMode)
      ↓ 只写字典（不立即生效）
      Live2dChar._CustomParameterDic[param] = CustomsParameterData{value@0x10, blendMode@0x14}
  → （下一个 LateUpdate）
  → 遍历字典，对每项调 BlendToValue(param, mode, value, weight)
```

### BlendToValue 的三种模式（`0x59DDEEB`）
```asm
cmp ebp, 2  ; Multiply   → MultiplyValueBy
cmp ebp, 1  ; Additive   → AddToValue
else        ; Override   → 直接写 Value
```

### 三个实现（逐指令）
```
AddToValue:        Value = Value + value * weight
MultiplyValueBy:   Value = Value * ((value - 1.0) * weight + 1.0)
Override:          Value = value（weight 只在 mode!=1,2 时参与，需另查）
```

## 关键认知
1. **参数叠加是「字典收集 → 统一 Blend」两阶段**，不是「谁最后写谁赢」
2. `weight` 是插值权重，不是优先级
3. `Multiply` 用的是 `(value-1)*weight+1` 这个特殊形式（保证 weight=0 时是 no-op）

## 我们的实现（对比）
见下方读数。
"""
import re
import sys
import os

sys.stdout.reconfigure(encoding='utf-8')

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
HTML = os.path.join(ROOT, 'gallery_src', 'index.html')


def main():
    src = open(HTML, encoding='utf-8').read()
    lines = src.split('\n')

    print('=' * 96)
    print('参数机制对比：游戏（反汇编证死） vs 我们（自造）')
    print('=' * 96)

    print('''
【游戏】
  AddToValue       Value = Value + value * weight
  MultiplyValueBy  Value = Value * ((value - 1.0) * weight + 1.0)
  Override         Value = value
  两阶段：AddParameterValue 收集进 _CustomParameterDic → LateUpdate 统一 Blend
  没有「优先级表」，weight 是插值权重

【我们的 paramExec（自造）】
''')

    # 读 paramExec 定义
    i = src.find('paramExec')
    if i < 0:
        print('  ✗ 未找到 paramExec')
        return 0
    ln = src.count('\n', 0, i) + 1
    # 往上找注释块
    start = max(0, ln - 40)
    for k in range(start - 1, min(ln + 30, len(lines))):
        t = lines[k]
        if 'paramExec' in t or 'commit' in t or 'priority' in t or '优先级' in t:
            print(f'  {k+1:5d}| {t.strip()[:118]}')

    print('''
【差异（这就是「参数保留不对」的根源）】

| 项 | 游戏 | 我们 |
|---|---|---|
| 写入方式 | 先收集进字典，LateUpdate 统一 Blend | 立即 setParameterValueById |
| 叠加语义 | Add / Multiply / Override 三选一（真源数据里带 mode） | 「谁最后写谁赢」 |
| weight | 插值权重（影响叠加强度） | 无此概念 |
| 顺序 | 字典遍历（Dictionary 无序，但每个参数只出现一次） | 按代码执行顺序 |

⇒ 「参数保留」这个名字本身就是错的描述。
   游戏的机制是「**每帧重建参数状态**」：字典每帧清空、重新收集、统一 Blend。
   不是「保留」，是「**本帧没有来源就回到默认/或不受影响**」。
''')

    # 检查我们有没有用 blendMode
    print('【我们用了真源的 blendMode 吗】')
    for pat in ('blendMode', 'BlendToValue', 'Additive', 'Multiply', 'override'):
        n = len(re.findall(pat, src))
        print(f'  {pat:<16}{n} 次')
    print('''
  ⇒ 若 blendMode 出现 0 次，说明我们完全没用真源的叠加语义，
     所有参数都按「直接赋值」处理 —— 这就是结构性错误的证据。
''')
    return 0


if __name__ == '__main__':
    sys.exit(main())

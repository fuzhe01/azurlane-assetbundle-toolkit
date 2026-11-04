#!/usr/bin/env python3
"""D 阶段 R1 盘点：把 Lua 的参数推进机制与我们的实现对照。

## 真源（live2ddrag.lua）
```lua
stepParameter 的固定顺序（608-622）：
  ①updateStepData ②updateActiveState ③updateTrigger ④updateParameterUpdateFlag
  ⑤updateGyro ⑥updateDrag ⑦updateCircleDrag ⑧updateReactValue
  ⑨updateParameterValue ⑩updateRelationValue ⑪checkReset

updateParameterValue（803-831）三态：
  ① delayTargetTime > 0  ⇒ 只递减，return
  ② prepareTargetValue 且 !l2dIsPlaying ⇒ 应用待定目标
  ③ _parameterUpdateFlag 且 value≠target：
       |Δ| < 0.05          ⇒ 直接到目标（死区）
       smoothTime > 0      ⇒ CustomSmoothValue
       否则                 ⇒ 直接到目标
```

## 本页现状（要从代码里查）
- `setParamSmooth` 是否有死区（|Δ|<0.05 直接到目标）？
- 拖动是否用 `offsetX/offsetY` 做灵敏度除法？
- 参数推进是否有 `_parameterUpdateFlag` 这种"本帧是否该写"的开关？

## 判据
对每一条，在 gallery_src/index.html 里找对应实现：
- 有且语义一致 ⇒ ✅
- 有但语义不同 ⇒ ⚠️ 差异
- 无 ⇒ ❌ 缺

用法:
  py -3 scripts/diag/d_impact_audit.py
"""
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
HTML = os.path.join(ROOT, 'gallery_src', 'index.html')


PROBES = [
    ('D1 死区 |Δ|<0.05 直接到目标', [r'0\.05', r'setParamSmooth', r'deadband|死区']),
    ('D2 smooth 缓动', [r'setParamSmooth', r'_tau', r'Math\.exp\(-dt']),
    ('D3 拖动灵敏度 offsetX/offsetY', [r'offset_x|offsetX', r'offset_y|offsetY']),
    ('D4 延迟应用（播动作时不应用待定目标）', [r'prepareTarget|pendingTarget|pending']),
    ('D5 本帧是否该写（_parameterUpdateFlag 等价物）', [r'_parameterUpdateFlag|updateFlag|shouldWrite']),
    ('D6 revert 回弹', [r'revert_smooth|revertSmooth|revert']),
    ('D7 range/range_abs 夹紧', [r'clampRange|fixParameterTarget|rangeAbs|range_abs']),
    ('D8 relation 关联参数', [r'relation|RELATION']),
    ('D9 gyro 陀螺仪', [r'gyro']),
    ('D10 圆形拖拽', [r'circleDrag|offset_circle|offsetCircle']),
]


def main():
    src = open(HTML, encoding='utf-8').read()
    lines = src.split('\n')

    print('=' * 92)
    print('D 阶段 R1 盘点：Lua 参数推进机制 vs 本页实现')
    print('=' * 92)

    for label, pats in PROBES:
        print(f'\n▌{label}')
        total = 0
        for p in pats:
            hits = [(i + 1, l.strip()[:110]) for i, l in enumerate(lines) if re.search(p, l)]
            total += len(hits)
            if hits:
                print(f'  模式 `{p}`: {len(hits)} 处')
                for ln, t in hits[:3]:
                    print(f'    {ln:5d}| {t}')
            else:
                print(f'  模式 `{p}`: 0 处')
        mark = '✅ 有实现' if total else '❌ 未找到'
        print(f'  ⇒ {mark}')

    # ---------- 汇总 ----------
    print('\n' + '=' * 92)
    print('【已知的本页机制来源】')
    print('  · `setParamSmooth` —— 参数平滑（对应真源 smooth）')
    print('  · `revert` / `revert_smooth` —— 松手回弹')
    print('  · `costumePins` —— 换装固定')
    print('  · `_writeDefaults` —— 变体切换清残留')
    print('  · `state_set_by_group` —— 跨状态参数')
    print()
    print('【真源里我们可能缺的】')
    print('  · 死区 |Δ|<0.05（避免无意义的微动）')
    print('  · `_parameterUpdateFlag`（每帧是否该写）')
    print('  · `prepareTargetValue` 延迟应用（播动作期间不应用）')
    print('  · `updateParameterValue` 的 `delayTargetTime` 分支')
    return 0


if __name__ == '__main__':
    sys.exit(main())

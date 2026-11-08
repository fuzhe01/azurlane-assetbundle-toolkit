#!/usr/bin/env python3
"""S721 落地平滑层文档 + 技能。"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
TD = os.path.join(ROOT, 'docs', 'TROUBLESHOOTING.md')
SK = os.path.join(ROOT, '.agents', 'skills', 'live2d-web-runtime-integration',
                  'SKILL.md')

TD_LINES = [
    '',
    '## S709-S721. 平滑层：算法纠正 + 三步落地 + 环境限制（2026-11-08）',
    '',
    '### 一、🔴 审核纠正了我（和它自己）的算法错误',
    '',
    '```',
    '我原方案：「每帧用 CustomSmoothValue 从当前值向目标值**平滑**」（指数逼近）',
    '审核承认：这句描述是它上一轮给的，而它只读了**调用点**、没读**实现**',
    '',
    '真源实现（`live2dextend.lua:156-164` 逐字）：',
    '  slot3 = min(max((slot3 or 0) + (slot4 or Time.deltaTime), 0), slot2)',
    '  return slot0 + (slot1 - slot0) * slot3 / slot2, slot3',
    '⇒ **从固定起点向目标线性插值**（累计时间）',
    '⇒ 在 T 时刻**精确到达**；与帧率无关',
    '⇒ 与"每帧逼近"行为差异极大：指数逼近**永不精确到达**、且依赖帧率',
    '```',
    '',
    '**审核自评**：「说『某函数是 X 算法』前必须读它的实现，不能只读调用点」——',
    '调用点能告诉你"传了什么参数"，不能告诉你"怎么算"。',
    '',
    '### 二、审核另外指出的四点（我原方案全漏）',
    '',
    '```',
    '① **两套时长**：推进用 `smooth`，回弹用 `smoothRevert`（live2ddrag.lua:285）',
    '② **`parameterSmooth` 是「已用时间」累加器**，setTargetValue 时**清零**（L574）',
    '③ **起点 = 旧目标**（不是当前渲染值）⇒ **会产生跳变，这是真源行为**',
    '   ⇒ 「二次改目标必须无跳变」这个直觉判据是**错的**',
    '④ **还有第三条平行路径**：`Mathf.SmoothDamp`（L892，给 relation_parameter）',
    '   ⇒ 与 CustomSmoothValue **不是同一算法**',
    '```',
    '',
    '### 三、三项数据核查（S711，其中一项否定了我原方案）',
    '',
    '```',
    '① `smooth` **单位 = 毫秒**',
    '   中位数 100（100 出现 2222 次）；150/200/50 次之',
    '   侧面证据：`revert` 已取证为毫秒，同行的 smooth 与之同域',
    '',
    '② **同一 parameter 多行且 smooth 不同 = 48 个**',
    '   touch_drag1 有 12 个不同值（10 / 20 / 35 / 50 / 75 / 80 / 100 / 150 / 180 / 200 / 700 / 3000）',
    '   ⇒ **必须按「行」配置，不能按「参数」**',
    '   ⇒ **这否定了我原方案里的"按参数启用"**',
    '',
    '③ `relation_parameter` 非空 = **52 行**',
    '   ⇒ 需要两套平滑算法（CustomSmoothValue + SmoothDamp）',
    '```',
    '',
    '### 四、三步落地（风险逐级释放）',
    '',
    '```',
    '第1步（S713）：影子计算，**不改行为**',
    '  · 对白名单参数额外算一份平滑值 ⇒ 写 `__l2SmoothShadow`',
    '  · **仍写原值到 core**',
    '  · 默认关闭（`__l2SmoothCfg={on:false,apply:false}`）',
    '  · 验证：WF-16 仍 **18/19** ⇒ **零影响** ✅',
    '',
    '第2步（S717）：算法独立验收（7 条判据，**纯函数**）',
    '  ① 线性插值（等间隔 elapsed ⇒ 值等差）        ✅',
    '  ② 用时精确（elapsed==dur ⇒ 恰好 target）      ✅',
    '  ③ 阴性对照（dur=0 ⇒ 一帧到位）                ✅',
    '  ④ **帧率无关性**（60 步 vs 20 步到达同值，Δ=0）✅',
    '  ⑤ 起点=旧目标（真源语义，会产生跳变）         ✅',
    '  ⑥ 到达后静止（T 后不再变化）                  ✅',
    '  ⑦ clamp（elapsed<0 ⇒ 钳到 start）              ✅',
    '  ⑧ 反向（target<start）也单调                  ✅',
    '  ⑨ **交叉复算**（两份独立实现逐点一致，mismatch=0）✅',
    '  ⇒ 判据⑨是**假绿防线**：若纯函数与生效路径是两份实现，'
    '「验的和跑的就不是一个」',
    '',
    '第3步（S718/S720）：加 `apply` 开关（与影子**共用同一份 `_sv`**）',
    '  · `apply=true` ⇒ 用平滑值替代原值写 core',
    '  · 端到端实测：`applied: {"Stock2":4}` / `pinSkip: {}` / 页面仍健康 ✅',
    '  · 默认 `apply=false` ⇒ 行为完全不变',
    '```',
    '',
    '### 五、🔴 两条必须记录的环境限制（否则后来人会白费力气）',
    '',
    '```',
    '① **headless 帧间隔实测 ~285~313ms**（rAF 约 3.2~3.5 Hz）',
    '   而真源 `smooth` 中位数 = **100ms**',
    '   ⇒ **帧间隔 > 平滑时长** ⇒ elapsed 一帧就满 ⇒ **采不到中间值**',
    '   ⇒ headless 里验平滑，必须满足「**时长 >> 帧间隔**」',
    '     加测试专用出口 `__l2SmoothDurOverride`（产品路径永不设置）把时效拉长到 1500ms',
    '',
    '② **高频 put 会与产品每帧自己的 put 竞态**',
    '   产品 state_sets 每帧写参数默认值 ⇒ 用 `setTimeout(0)` 高频 put 目标',
    '   ⇒ target 反复重置 ⇒ elapsed 停在同一值 ⇒ 测不出',
    '   ⇒ 判据：端到端测平滑**不能靠高频外部驱动**',
    '```',
    '',
    '### 六、⇒ 判据（四条）',
    '',
    '```',
    '① **说「某函数是 X 算法」前必须读它的实现，不能只读调用点**',
    '   审核原先只读了 L820-830 的调用 ⇒ 说是"每帧逼近"',
    '   读了 `live2dextend.lua:156-164` 才发现是**线性插值**',
    '   ⇒ 而这个错误描述**已经传导到我的设计里** ⇒ 连带返工',
    '',
    '② **验算法与验集成必须分离**',
    '   headless 的帧率不足以验短时平滑 ⇒ 端到端测不出',
    '   ⇒ 验算法用**纯函数**（不受产品干扰）；验集成留到切换后做冒烟',
    '',
    '③ **纯函数与生效路径必须共用同一份实现**',
    '   若各写一份 ⇒ "验的和跑的不是一个" ⇒ 假绿',
    '   ⇒ 加**交叉复算**判据（两份独立实现逐点比对，必须零不一致）',
    '',
    '④ **「直觉判据」要拿真源验**',
    '   我直觉认为"二次改目标必须无跳变"，而真源是「起点=旧目标」⇒ **必然跳变**',
    '   ⇒ 判据：凡是"应该/不应该"层面的断言，先查真源有没有反例',
    '```',
    '',
]

SK_ADD = '''
### 28.8 平滑层（Cubism per-drag 参数平滑）的四条硬事实（2026-11-08）

```
① **算法是「固定起点 + 累计时间线性插值」，不是「每帧向目标逼近」**
   真源 `live2dextend.lua:156-164`：
     elapsed = clamp(elapsed + dt, 0, dur)
     value   = start + (target - start) * elapsed / dur
   ⇒ 在 T 时刻**精确到达**；与帧率无关
   ⇒ 指数逼近永不精确到达、且依赖帧率 ⇒ 两者不可混用

② **两个时长字段**：推进用 `smooth`，回弹用 `smoothRevert`
   `setTargetValue` 时**累加器清零**（parameterSmooth=0）
   ⇒ 用 `revert` 判断"是否回弹"，用 `smoothRevert` 做回弹时长

③ **起点 = 旧目标**（不是当前渲染值）⇒ **必然产生跳变**
   ⇒ 不许用"无跳变"当判据（我踩过：直觉判据与真源相反）

④ **smooth 单位是毫秒**（中位数 100）；同一 parameter 可能有多行不同 smooth
   （实测 48 个参数有多值，`touch_drag1` 有 12 个值 10~3000）
   ⇒ **必须按「行」配置，不能按「参数」**
```

**隔离做法（安全启用）**：默认关闭 + 白名单；影子模式先算不生效，验证零影响后再切 apply。

### 28.9 headless 验平滑的两条环境限制（务必先读）

```
① **帧间隔 ~285~313ms**（rAF ~3.2Hz）而真源 smooth 中位数 100ms
   ⇒ 帧间隔 > 平滑时长 ⇒ **采不到中间值**
   ⇒ 必须用「时长覆盖」把时效拉长（如 1500ms），或改用有头浏览器

② **高频 put 会与产品每帧自己的 put 竞态** ⇒ target 反复重置
   ⇒ 端到端测平滑不能靠高频外部驱动
```

### 28.10 纯函数验算法 + 交叉复算（防"验的和跑的不是一个"）

```
验算法用纯函数（不受产品干扰），但纯函数必须与生效路径**共用同一份实现**
⇒ 再加**交叉复算**：让两份独立实现逐点比对，必须零不一致
⇒ 若各写一份且不比对 ⇒ 假绿（验的那个不是跑的那个）
```
'''


def main():
    # ① TROUBLESHOOTING
    raw = io.open(TD, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in raw else '\n'
    t = raw.replace('\r\n', '\n')
    if '## S709-S721' in t:
        print('TROUBLESHOOTING 已存在')
    else:
        t = t.rstrip('\n') + '\n' + '\n'.join(TD_LINES)
        io.open(TD, 'w', encoding='utf-8', newline='').write(t.replace('\n', nl))
        print('已追加 S709-S721')

    # ② 技能
    st = io.open(SK, encoding='utf-8', newline='').read()
    snl = '\r\n' if '\r\n' in st else '\n'
    ss = st.replace('\r\n', '\n')
    if '28.8 平滑层' in ss:
        print('技能已存在 28.8')
    else:
        m = re.search(r'version:\s*([\d.]+)', ss)
        if m:
            old = m.group(1)
            parts = old.split('.')
            parts[-1] = str(int(parts[-1]) + 1)
            ss = ss.replace('version: %s' % old,
                            'version: %s' % '.'.join(parts), 1)
            print('技能 version %s -> %s' % (old, '.'.join(parts)))
        ss = ss.rstrip('\n') + '\n' + SK_ADD
        io.open(SK, 'w', encoding='utf-8', newline='').write(ss.replace('\n', snl))
        print('已追加 28.8/28.9/28.10')
    return 0


if __name__ == '__main__':
    sys.exit(main())
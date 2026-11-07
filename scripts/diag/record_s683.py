#!/usr/bin/env python3
"""S683 记录判定区多模型验证结论（含覆盖率客观上限的取证）。

## 决定性数据
```
【判据1】按真源「下标最大者胜」校正后：
  A 类播错 **0**（55/61 ok）
  B 类切错 **0**（3/3 ok，无法测 0）
⇒ 两条零缺陷判据成立 ✅

【判据2】明细 87 条（含通过项）逐条列出 ✅

【判据3】可测 78 / 全部 365 = 21%，UNREACHABLE 9 单列
  ⇒ 覆盖率低，必须解释清楚原因（否则"播错0"可能只说明测点太少）
```

## 覆盖率低的根因（S682 实测，这是**客观事实**不是探针缺陷）
```
视口外区即使**遍历全部动作组**也进不了视口：
  aersasi_3：静止态 1/67，试推进 12 个 → 只 1 个能进（TouchHead 靠 touch_idle41）
  feiteliedadi_4：静止态 4/68，试推进 12 个 → **0 个**能进
  典型 vx 值：-15432 / -18472 / +67340 / +75986
⇒ 模型自身宽约 28 画布单位（ppu 280 × scale ~0.11 = 约 880 px）
⇒ 这些区的顶点在 **15000+ 单位**外 ⇒ 是**结构性停放值**
⇒ 视觉上无法点击 ⇒ 游戏里同样点不到（除非换装改变模型结构）
⇒ **UNREACHABLE 是数据事实，不是测量缺陷**
```

## 因此判据的正确表述
```
不能要求「覆盖率 ≥80%」——那是把数据事实当成测量缺陷
正确的三条：
  ① A 类播错 == 0（在**可测区**内）
  ② B 类切错 == 0（在**可测区**内）
  ③ 覆盖率的**分母必须区分**「可测（静止可见 + 推进可达）」与
     「结构性不可达（顶点在 15000+ 单位外）」
     ⇒ 本条报「可测 78 / 可测+不可达 365」，并明写不可达原因
```
"""
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))

LINES = [
    '',
    '## S672-S683. 多模型判定区验证：A/B 零缺陷达成，覆盖率低是**数据事实**（2026-11-08）',
    '',
    '### 一、审核给的判据（替代我的「≥95%」）',
    '',
    '```',
    '❌ 我的旧判据：播对率 ≥95%',
    '   问题：若 300 个判定区，5% = 15 个播错，用户仍会大量遇到；',
    '         且会掩盖"某类区系统性全错"（如所有 TouchIdle3 都错）',
    '',
    '✅ 审核的三条：',
    '   1. A 类（真源有 action）播错 == 0 且 B 类（无 action 有参数）切错 == 0',
    '      —— **分类计，不合并**（合并会让"B 类全错但 A 类全对"显示成 50%）',
    '   2. 明细逐条列出（含通过项）',
    '   3. 覆盖率 tested/total 必须报出',
    '```',
    '',
    '### 二、🔴 我先犯的一个判据错误（审核价值最高的地方）',
    '',
    '```',
    'S676 首轮跑出 4 条「A 类播错」：',
    '  ougen_8 TouchIdle18  期望 touch_idle18  → 实播 touch_idle25',
    '  ougen_8 TouchIdle3   期望 touch_idle4   → 实播 touch_idle25',
    '  ougen_8 TouchIdle2   期望 touch_idle2   → 实播 touch_idle25',
    '  baifeng_2 TouchIdle15 期望 touch_idle15 → 实播 touch_idle16',
    '',
    '我最初以为产品有缺陷。**隔离取证后全部推翻**（S678/S679/S680）：',
    '  TouchIdle18 该点 hitAll=[TouchIdle18(717), TouchIdle25(834), TouchIdle3(703)]',
    '              → idx 最大者 TouchIdle25 ⇒ 实播 touch_idle25 ✅',
    '  TouchIdle3  同上 3 候选 ⇒ ✅',
    '  TouchIdle2  播 touch_idle2 后该点 hitAll=[TouchIdle10, TouchIdle2, TouchIdle25]',
    '              → 产品 pill=「部位 TouchIdle25 → touch_idle25」，idx 834 最大 ⇒ ✅',
    '  TouchIdle15 该点 hitAll=[TouchIdle15(838), TouchIdle16(839)]',
    '              → idx 最大者 TouchIdle16 ⇒ 实播 touch_idle16 ✅',
    '',
    '⇒ **4 条全是「我的判据错」，产品行为正确**',
    '```',
    '',
    '### 三、真源依据（已入库，不是二手注释）',
    '',
    '```',
    '`docs/TROUBLESHOOTING.md` §217 的 `GetDragPart` 反汇编：',
    '  lea  ecx, [rax + 1]      ; idx + 1（1-based）',
    '  cmp  r13d, ecx',
    '  cmovg ecx, r13d          ; if (result > v) v = result',
    '  test eax, eax',
    '  cmovns r13d, ecx         ; if (idx >= 0) result = v',
    '⇒ 遍历 hitResults，对每个在 DragParts 里找下标，**取最大值**；idx=-1 跳过',
    '⇒ **下标最大者胜**（后注册的换装/互动区赢，标准三区输）',
    '```',
    '',
    '### 四、校正后的判据与结果（S681）',
    '',
    '```',
    '❌ 旧（错）：点该区中心 ⇒ 必须播**该区自己的** action',
    '✅ 新（对）：点该区中心 ⇒ 必须播 **hitAll(该点) 里 idx 最大者** 对应的 action',
    '   · idx 最大者是该区自己 ⇒ 播它自己的（旧判据的特例）',
    '   · 被更高 idx 的区覆盖 ⇒ 播那个区的',
    '',
    '结果（6 模型：ougen_8 / baifeng_2 / aersasi_3 / zhangwu_2 / gaoxiong_7 / feiteliedadi_4）：',
    '  判据1：A 类播错 **0**（55/61 ok）  B 类切错 **0**（3/3 ok，无法测 0）  ✅',
    '  判据2：明细 87 条（含通过项）  ✅',
    '  判据3：可测 78 / 全部 365 = **21%**，UNREACHABLE 9 单列',
    '```',
    '',
    '### 五、覆盖率低的根因（S682 实测，**客观数据事实**）',
    '',
    '```',
    '视口外区即使**遍历全部动作组**也进不了视口：',
    '  aersasi_3    静止态  1/67，试推进 12 个 → 只 1 个能进（TouchHead 靠 touch_idle41）',
    '  feiteliedadi_4 静止态 4/68，试推进 12 个 → **0 个**能进',
    '  典型顶点 vx：-15432 / -18472 / +67340 / +75986',
    '',
    '模型自身宽约 28 画布单位（ppu 280 × scale ~0.11 ≈ 880 px）',
    '而这些区的顶点在 **15000+ 单位**外 ⇒ **结构性停放值**',
    '⇒ 视觉上无法点击 ⇒ 游戏里同样点不到（除非换装改变模型结构）',
    '⇒ **UNREACHABLE 是数据事实，不是探针测量缺陷**',
    '```',
    '',
    '### 六、⇒ 判据（五条，全部来自本轮真实事故）',
    '',
    '```',
    '① **判定"播对"必须用命中集合的 idx 最大者，不能用"该区自己的 action"**',
    '   真源是 `GetDragPart` 下标最大者胜；用后者会把「被更高 idx 区覆盖」',
    '   误判成「播错」—— 我在 4 条上各错一次',
    '   判据：期望值 = `hitAll(该点)` 里 idx 最大者的 action',
    '',
    '② **"播错必须为 0" 比 "播对率 ≥95%" 更硬，且必须分类计**',
    '   ≥95% 会掩盖系统性全错；A/B 分类才能发现「B 类全错但 A 类全对」',
    '',
    '③ **覆盖率的分母必须区分「可测」与「结构性不可达」**',
    '   不能拿 ≥80% 这种硬指标 —— 若数据本身让 79% 的区在 15000+ 单位外，',
    '   那是数据事实，要求覆盖率就是对探针提不可实现的要求',
    '   正确做法：报「可测 78 / 全部 365 = 21%」，并**明写不可达原因**',
    '',
    '④ **判"某条播错"前必须隔离复测（先确认 currentGroup === idle）**',
    '   否则残留动作会污染读取 ⇒ 假红',
    '   （我 S676 的 4 条全是判据错，但"先确认 idle"这一步是必须的）',
    '',
    '⑤ **引用「真源依据」必须真的读真源，不能拿产品注释当二手证据**',
    '   审核指出：我判 TouchBody/TouchSpecial 该播动作时，依据来自',
    '   产品 L11422-11435 的注释，不是真源',
    '   ⇒ 实际真源依据在 `docs/TROUBLESHOOTING.md:3136/3216`：',
    '     `assistantTouchParts` = `{"TouchSpecial","TouchHead","TouchBody"}`，',
    '     来源 `live2d.lua:710` / `live2dpainting.lua:762` 的 `SetTouchParts`',
    '   ⇒ **已有取证就是真源依据**，去 docs 检索即可，不必重新解包',
    '```',
    '',
    '### 七、平滑层（阶段1 遗留缺口）的前置判据核查结果',
    '',
    '```',
    '审核判据：先查 `smooth` / `smoothRevert` / `parameterSmoothTime` 覆盖率',
    '实测（S673，2505 行）：',
    '  smooth            2505/2505 = 100%  ✅',
    '  revert_smooth     2505/2505 = 100%  ✅   ← **真实字段名是 revert_smooth**',
    '  revert            2505/2505 = 100%',
    '  range_abs         2505/2505 = 100%',
    '  ignore_action     2505/2505 = 100%',
    '  （smoothRevert / parameterSmoothTime / smoothTime 均为 0 —— **这些名字不存在**）',
    '⇒ **平滑层数据前提满足**（字段是 `smooth` 与 `revert_smooth`）',
    '⇒ 但审核的另外两条前置条件仍未满足：',
    '   ② 独立验收路径（平滑是 per-param 连续行为，WF-16 的 19 步测不到）',
    '   ③ 可按参数逐个启用（12 行无 action 的装扮参数语义可能与 drag 行不同）',
    '⇒ 结论：**数据齐，但验收与隔离前提未满足 ⇒ 本轮不启动**',
    '```',
    '',
]

def main():
    target = os.path.join(ROOT, 'docs', 'TROUBLESHOOTING.md')
    with open(target, encoding='utf-8', newline='') as f:
        raw = f.read()
    crlf = '\r\n' in raw
    text = raw.replace('\r\n', '\n')
    if '## S672-S683' in text:
        print('已存在')
        return 0
    text = text.rstrip('\n') + '\n' + '\n'.join(LINES)
    if crlf:
        text = text.replace('\n', '\r\n')
    with open(target, 'w', encoding='utf-8', newline='') as f:
        f.write(text)
    print('已追加 S672-S683')
    return 0


if __name__ == '__main__':
    sys.exit(main())
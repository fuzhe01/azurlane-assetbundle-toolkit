#!/usr/bin/env python3
"""S684 把本轮三条判据写进技能 + 更新 PROJECT_STATUS。"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
SK = os.path.join(ROOT, '.agents', 'skills', 'live2d-web-runtime-integration',
                  'SKILL.md')
PS = os.path.join(ROOT, 'PROJECT_STATUS.md')

ADD = '''
## §28. 判定区命中判据（2026-11-08，多模型验证后校正）

### 28.1 判定「播对」必须用命中集合的 idx 最大者，不能用「该区自己的 action」

```
真源 `GetDragPart` 反汇编（docs §217）：
  cmovg ecx, r13d          ; if (result > v) v = result
  cmovns r13d, ecx         ; if (idx >= 0) result = v
⇒ 遍历 hitResults，对每个在 DragParts 里找下标，**取最大值**
⇒ **下标最大者胜**（后注册的换装/互动区赢）

❌ 错误判据：点该区中心 ⇒ 必须播**该区自己的** action
✅ 正确判据：点该区中心 ⇒ 必须播 **hitAll(该点) 里 idx 最大者** 的 action

我在 4 条上各错一次（ougen_8 TouchIdle18/3/2、baifeng_2 TouchIdle15）：
  该点实际有 2~3 个候选区重叠，idx 最大者是**别的区** ⇒ 播那个区的动作是对的
  而我按"该区自己的 action"判 ⇒ 全判成"播错" ⇒ 4 条假红
```

### 28.2 「播错必须为 0」优于「播对率 ≥95%」，且必须分类计

```
A 类：真源有 action（该播动作）
B 类：真源无 action 但有 parameter（该切参数）
C 类：两者都无

判据：**A 类播错 == 0 且 B 类切错 == 0**，分类计不合并
⇒ 合并成"播对率"会让「B 类全错但 A 类全对」显示成 50%，掩盖系统性缺陷
⇒ ≥95% 的阈值在 300 个区时允许 15 个错，用户仍会大量遇到
```

### 28.3 覆盖率的分母必须区分「可测」与「结构性不可达」

```
事故背景：首轮 6 模型覆盖率只有 21%（78/365），我一度想"必须提到 ≥80%"。
实测（遍历全部动作组）后确认这是**数据事实**：
  aersasi_3      静止 1/67，试推进 12 个 → 只 1 个能进
  feiteliedadi_4 静止 4/68，试推进 12 个 → **0 个**能进
  典型顶点 vx：-15432 / -18472 / +67340 / +75986
⇒ 模型宽约 28 画布单位（约 880 px），这些区在 **15000+ 单位**外
⇒ 结构性停放值 ⇒ 视觉上无法点击 ⇒ 游戏里同样点不到

⇒ 判据：报「可测 X / 全部 Y」，并**明写不可达原因**；
   不能对探针提「覆盖率 ≥80%」这种数据本身不允许的硬指标
```

### 28.4 引用「真源依据」必须真的读真源，不能拿产品注释当二手证据

```
我的错：判 TouchBody/TouchSpecial 该播 touch_body/touch_special 时，
        依据来自产品 L11422-11435 的注释，不是真源。
审核指出后查 docs 才发现真源依据早已入库：
  docs/TROUBLESHOOTING.md:3136 / 3216
  `assistantTouchParts` = `{"TouchSpecial","TouchHead","TouchBody"}`
  来源 `live2d.lua:710` / `live2dpainting.lua:762` 的 `SetTouchParts(...)`

⇒ 判据：① 优先去 docs 检索已有取证（本项目有 600+ 条 §编号）；
        ② 若要用"代码注释说真源如此"当依据，必须再往前一步核实，
           或明确标注"二手证据，待核实"
```

### 28.5 判「某条播错」前必须隔离复测

```
必须做：① 强制回 idle 并**轮询到 currentGroup === 'idle'**；
        ② 当场重算坐标（模型在呼吸中摆动，跨帧即过期）；
        ③ 点击后**轮询到变化**，不固定时刻采样
⇒ 否则残留动作会污染读取 ⇒ 假红
```

'''

NEW_PS = '''
#### 2.10.3 判定区多模型验证（2026-11-08，按审核三条判据）

**判据（审核给，替代我原来的「≥95%」）**
```
A 类（真源有 action）播错 == 0
B 类（无 action 有参数）切错 == 0
明细逐条列出（含通过项）+ 覆盖率 tested/total 必须报出
```

**结果（6 模型：ougen_8 / baifeng_2 / aersasi_3 / zhangwu_2 / gaoxiong_7 / feiteliedadi_4）**

| 判据 | 结果 |
|---|---|
| A 类播错 | **0**（55/61 ok） |
| B 类切错 | **0**（3/3 ok，无法测 0） |
| 明细 | 87 条，含通过项 |
| 覆盖率 | 78 / 365 = **21%**，UNREACHABLE 9 单列 |

**🔴 我在此犯的判据错误（审核价值最高处）**
```
我最初按「点该区 ⇒ 必须播该区自己的 action」判 ⇒ 报 4 条 A 类播错
隔离取证后全部推翻：真源 `GetDragPart` 是**下标最大者胜**
  TouchIdle18 该点 hitAll=[TouchIdle18(717), TouchIdle25(834), TouchIdle3(703)]
              ⇒ idx 最大者 TouchIdle25 ⇒ 实播 touch_idle25 **正确**
  baifeng TouchIdle15 该点 hitAll=[TouchIdle15(838), TouchIdle16(839)]
              ⇒ idx 最大者 TouchIdle16 ⇒ 实播 touch_idle16 **正确**
⇒ 4 条全是「我的判据错」，产品行为正确
```

**覆盖率低是数据事实（非测量缺陷）**
```
遍历全部动作组后仍有大量区进不了视口：
  aersasi_3      静止 1/67，试推进 12 个 → 只 1 个能进
  feiteliedadi_4 静止 4/68，试推进 12 个 → **0 个**能进
  典型顶点 vx：-15432 / -18472 / +67340 / +75986
模型宽约 28 画布单位（约 880 px），这些区在 15000+ 单位外 ⇒ **结构性停放值**
⇒ 视觉上点不到，游戏里同样点不到
```

**平滑层（阶段1 遗留）前置判据核查**
```
smooth           2505/2505 = 100%  ✅
revert_smooth    2505/2505 = 100%  ✅  ← 真实字段名（不是 smoothRevert）
revert / range_abs / ignore_action 均 100%
⇒ 数据前提满足；但「独立验收路径」与「按参数逐个启用」两条前提未满足
⇒ 本轮不启动（记已知缺口 + 引入条件）
```

'''


def main():
    # ① 技能
    text = io.open(SK, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in text else '\n'
    t = text.replace('\r\n', '\n')
    if '§28. 判定区命中判据' in t:
        print('技能已存在 §28')
    else:
        m = re.search(r'version:\s*([\d.]+)', t)
        if m:
            old = m.group(1)
            parts = old.split('.')
            parts[-1] = str(int(parts[-1]) + 1)
            new = '.'.join(parts)
            t = t.replace('version: %s' % old, 'version: %s' % new, 1)
            print('技能 version %s -> %s' % (old, new))
        t = t.rstrip('\n') + '\n' + ADD
        io.open(SK, 'w', encoding='utf-8', newline='').write(t.replace('\n', nl))
        print('已追加 §28（5 小节）')

    # ② PROJECT_STATUS
    pt = io.open(PS, encoding='utf-8', newline='').read()
    pnl = '\r\n' if '\r\n' in pt else '\n'
    pp = pt.replace('\r\n', '\n')
    if '2.10.3' in pp:
        print('PROJECT_STATUS 已存在 2.10.3')
    else:
        anchor = '#### 2.10.2'
        i = pp.find(anchor)
        if i < 0:
            # 退回到文件末尾
            pp = pp.rstrip('\n') + '\n' + NEW_PS
        else:
            j = pp.find('\n#### ', i + 10)
            if j < 0:
                j = pp.find('\n### ', i + 10)
            if j < 0:
                j = len(pp)
            pp = pp[:j] + NEW_PS + pp[j:]
        pp = re.sub(r'\*\*生成时间\*\*[：:]\s*\S+',
                    '**生成时间**：2026-11-08', pp, count=1)
        io.open(PS, 'w', encoding='utf-8', newline='').write(pp.replace('\n', pnl))
        print('已插入 2.10.3')

    n = len(io.open(PS, encoding='utf-8', errors='ignore').read()
            .replace('\r\n', '\n').split('\n'))
    print('PROJECT_STATUS 行数: %d  超限=%s' % (n, n > 400))
    return 0


if __name__ == '__main__':
    sys.exit(main())
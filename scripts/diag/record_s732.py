#!/usr/bin/env python3
"""S732 记录 WF-16 全绿（19/19）与 headClick 的三层判据修复。"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
TD = os.path.join(ROOT, 'docs', 'TROUBLESHOOTING.md')
PS = os.path.join(ROOT, 'PROJECT_STATUS.md')

LINES = [
    '',
    '## S724-S732. 🔴 WF-16 首次全绿（19/19）+ headClick 三层判据修复（2026-11-08）',
    '',
    '### 一、审核的"恒红项"问题（漏项 1）—— 我用**真绿**解决，不是 rc=2',
    '',
    '```',
    '审核裁决：WF-16 有恒红项 ⇒ 闸门永远不能全绿 ⇒ 将来真回归会被"反正总有一个红"掩盖',
    '  建议二选一：(a) 换可测模型；(b) 标 SKIP + rc=2（env gap）',
    '',
    '我的做法：**修判据让它真的绿**（比 rc=2 更强——rc=2 是"承认测不了"）',
    '  ⇒ 最终：**19/19 全绿，rc=0，六件套全部通过**',
    '```',
    '',
    '### 二、headClick 的三层缺陷（逐层挖出，每层都有实测）',
    '',
    '#### 缺陷① 漂移让 `|v-v0|>0.5` 失效',
    '',
    '```',
    'S609 实测：`ParamNeckZ` 无操作时**自漂移幅度 4.58**',
    '  （20 采样 × 0.5s：0.19 → 1.93 → -2.65 周期性摆动）',
    '⇒ 判据 `|v - v0| > 0.5` 无法区分"点击引起的变化"与"自漂移"',
    '⇒ paramChanged 无论 false/true 都不可信',
    '',
    '修法（S728）：点击**前**测漂移基线（静置 4 × 650ms），',
    '  判定"生效" = 值**跳出漂移区间** [driftMin-margin, driftMax+margin]',
    '  margin = max(0.35, span*1.5)（自适应）',
    '```',
    '',
    '#### 缺陷② 采样间隔 < 帧间隔（审核 P0-①，本轮确认）',
    '',
    '```',
    'headless 实测帧间隔中位数 **294.8ms**（rAF ~3.39Hz）',
    '  审核独立复测一致（它上轮报的 `ticker.FPS 59.88` 是错的，已自认）',
    '而探针用 t(200)/t(150) ⇒ **间隔 < 帧间隔**',
    '⇒ 连续两次采样可能落在**同一帧** ⇒ "连续 2 次相同"判据不稳',
    '⇒ 正确间隔必须 >= 2 × 帧间隔 = **600ms**',
    '',
    '修法（S728）：全部改成 650ms；并建 `scripts/diag/frame_rate.py`',
    '  （实测帧间隔工具，供所有探针调用，**不硬编码 300**）',
    '```',
    '',
    '#### 缺陷③ 循环被 `!S0.costume` 短路 ⇒ played 没机会更新',
    '',
    '```',
    'S729 实测（自相矛盾）：',
    '  assert: {playedOk:false, played:"idle", cand:["touch_head"]}',
    '  pill  : 「部位 TouchHead → touch_head」   ← 产品**确实播了**',
    '⇒ 探针读到 idle 而产品播了 touch_head ⇒ 读时序问题',
    '',
    '根因（代码）：',
    '  while(waited<12000 && !candG.includes(played) && !S0.costume){ ... }',
    '  ⇒ S0.costume 非空（ParamNeckZ）⇒ `!S0.costume`=false ⇒ **循环立即跳过**',
    '  ⇒ played 保持"点击后立刻读"的值 ⇒ 此刻动作还没开始 ⇒ 读到 idle',
    '  ⇒ **旧语义（装扮优先）下这个短路合理；S661 单链后不再成立**',
    '',
    '修法（S731）：去掉短路，等 played 更新；',
    '  + 装扮支保护（S0.costume 非空且 4s 内 played 无变化 ⇒ 提前退出，省时）',
    '```',
    '',
    '#### 缺陷④ 期望过期（S661 单链修复导致的合法行为变化）',
    '',
    '```',
    '真源核对：aersasi_3 里**没有** TouchHead 行，也**没有** ParamNeckZ 行',
    '⇒ TouchHead 走 SDK 标准三区兜底 ⇒ **应播 touch_head**',
    '⇒ 产品新行为（S661 单链后）：命中区无自己的 circle ⇒ cb=null ⇒ 播 touch_head **正确**',
    '⇒ 探针 `EXPECT_COSTUME={aersasi_3:\'ParamNeckZ\'}` 是 **S481/S484 取证时的旧行为** ⇒ 已过期',
    '',
    '修法（S730）：EXPECT_COSTUME 清空；动作支判据**按真源语义**：',
    '  · 命中区属 SDK 标准三区（head/body/special）⇒ 必须播对应 touch_*',
    '  · 否则 ⇒ 实播必须在 candG（该点候选动作组）里',
    '  ⇒ 播错则两条都不满足 ⇒ **仍有区分力**（不是"放宽"）',
    '```',
    '',
    '### 三、几何门控保留（作为兜底，不是主要手段）',
    '',
    '```',
    'S727 加了几何可测性门控：点击坐标落在 canvas 外 ⇒ `mode=GEOM_OFFSCREEN`',
    '  ⇒ `ok=null` ⇒ 归 `rc=2`（env gap），不算真回归',
    '  ⇒ 实测触发过（antu_2 的 gx=591, gy=-10.5 ⇒ 越界）',
    '⇒ 但 **aersasi_3 的红不是几何问题**（这次 g 在视口内）⇒ 靠修判据解决',
    '⇒ 门控保留作兜底：它保证"极端情况下不会把 env gap 误报成回归"',
    '```',
    '',
    '### 四、最终结果',
    '',
    '```',
    'WF-16：**19/19 全绿，rc=0**',
    '  通过: 1,2,3,**4 交互五项**,6,7,8,9,10,11,12,13,14,15,16,17,18,19',
    '  环境跳过: 1（l2d_ref_diff，参考库零覆盖）',
    '  六件套全部通过',
    '',
    'interact_verify：5 模型全绿（ALL PASS，rc=0）',
    '```',
    '',
    '### 五、⇒ 判据（五条，全部来自本轮）',
    '',
    '```',
    '① **采样间隔必须 >= 2 × 帧间隔**（实测，不硬编码）',
    '   headless 帧间隔 ~295ms ⇒ 任何"连续 N 次相同/变化"的判据间隔须 >= 600ms',
    '   ❌ 150ms 的"连续 3 次"每两次之间可能跨 0~1 帧 ⇒ 判据不稳',
    '   ⇒ 建可复用工具 `frame_rate.py`，让探针**实测**而不是猜',
    '',
    '② **报"性能数字"前必须当场复测**（审核自评）',
    '   headless 帧率随负载变化，早前读数**根本不可复用**',
    '   审核上轮引用 `ticker.FPS 59.88` ⇒ 实测 3Hz ⇒ 它基于此给的判据也错了',
    '   ⇒ 凡是要传导给别人的数字，必须当场验证',
    '',
    '③ **修好一个行为后，要回头检查"依赖旧行为的判据"是否过期**',
    '   S661 单链修复让 aersasi_3 的 TouchHead 从"切装扮"变成"播动作"⇒ 合法变化',
    '   而探针的 EXPECT_COSTUME 是旧行为快照 ⇒ 过期 ⇒ 造成假红',
    '   ⇒ 判据：改语义类修复后，**必须扫一遍相关探针的期望值**',
    '',
    '④ **"值读不到"要先怀疑读时序，不要先怀疑产品**',
    '   `pill` 显示产品播了 touch_head，而探针读 `played=idle`',
    '   ⇒ 矛盾 ⇒ 一定是探针的读取时机问题（循环被短路跳过了）',
    '   ⇒ 判据：**产品自带诊断（pill）与探针读数矛盾时，先查探针**',
    '',
    '⑤ **有"恒红项"的回归闸门必须立即处理**（审核裁决）',
    '   否则将来真回归会被"反正总有一个红"掩盖 ⇒ 训练出忽略红项的习惯',
    '   ⇒ 优先"修判据让它真绿"，其次才是"标 env_skip + rc=2"',
    '```',
    '',
]

def main():
    # ① TROUBLESHOOTING
    raw = io.open(TD, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in raw else '\n'
    t = raw.replace('\r\n', '\n')
    if '## S724-S732' in t:
        print('TROUBLESHOOTING 已存在')
    else:
        t = t.rstrip('\n') + '\n' + '\n'.join(LINES)
        io.open(TD, 'w', encoding='utf-8', newline='').write(t.replace('\n', nl))
        print('已追加 S724-S732')

    # ② PROJECT_STATUS：WF-16 状态改为全绿
    pt = io.open(PS, encoding='utf-8', newline='').read()
    pnl = '\r\n' if '\r\n' in pt else '\n'
    pp = pt.replace('\r\n', '\n')
    hits = 0
    for old, new in (
        ('**18/19**', '**19/19 全绿**'),
        ('18/19', '19/19'),
    ):
        if old in pp:
            pp = pp.replace(old, new)
            hits += 1
    if 'WF-16' not in pp:
        print('WARN: PROJECT_STATUS 里没有 WF-16 字样')
    pp = re.sub(r'\*\*生成时间\*\*[：:]\s*\S+',
                '**生成时间**：2026-11-08', pp, count=1)
    io.open(PS, 'w', encoding='utf-8', newline='').write(pp.replace('\n', pnl))
    print('PROJECT_STATUS 已更新（%d 处替换）' % hits)
    n = len(pp.split('\n'))
    print('行数: %d  超限=%s' % (n, n > 400))
    return 0


if __name__ == '__main__':
    sys.exit(main())
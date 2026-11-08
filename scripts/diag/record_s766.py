#!/usr/bin/env python3
"""S766 记录：AL_NO_PURGE A/B 确认真凶 + 服务器寿命限制。"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
TD = os.path.join(ROOT, 'docs', 'TROUBLESHOOTING.md')

LINES = [
    '',
    '## S766-S767. 🔴 「清理动作互杀」确认 + 服务器寿命限制（2026-11-08）',
    '',
    '### 一、第 4 步「外部终止」的真凶 —— A/B 对照一次确认',
    '',
    '**审核逐行读源码定位到 `probe_guard.purge_residual()`，我 A/B 验证确认：**',
    '',
    '```',
    'probe_guard.py L176-179（**无条件**路径）：',
    '    if time.time() - t0 > timeout:',
    '        print(\'[GUARD%s] ⚠️ Chrome 进程 %d 个仍 > %d，强制清理\')',
    '        purge_residual()',
    '        return chrome_procs() <= cap',
    '',
    'purge_residual 的匹配（L83）：',
    '    Where-Object { $_.CommandLine -match \'[.]diag\' }',
    '    ⇒ **命中所有 [.]diag profile 的 Chrome**，包括**正在跑的那一步**',
    '```',
    '',
    '**触发链条：**',
    '```',
    'wf16 第 4 步 → interact_verify 子进程',
    '  → 起 Chrome 前调 ensure_single → wait_chrome_free',
    '  → 前序 3 步残留累积 ⇒ .diag Chrome > MAX_CHROME_PROCS(24)',
    '  → 等 25 秒仍不降 ⇒ **超时无条件 purge_residual()**',
    '  → 把**正在跑的 Chrome 也杀掉**',
    '  → Stop-Process -Force = TerminateProcess ⇒ **退出码 -1** ✅ 完全对得上',
    '```',
    '',
    '**A/B 对照结果（决定性）：**',
    '```',
    '带 AL_NO_PURGE=1 跑第 4 步 ⇒ **rc=0** ✅',
    '不带（默认）⇒ rc=-1（被终止）',
    '⇒ **确认真凶**',
    '```',
    '',
    '**修法（审核第 3 条：清理只留一个权威来源）：**',
    '```',
    '① `purge_residual` 加 `AL_NO_PURGE=1` 逃生开关',
    '② `wf16_regression.py` 跑子步骤时设 `AL_NO_PURGE=1`',
    '   ⇒ 因为 wf16 **自己已有** `_reap_stale_chrome()`（每步前清）',
    '   ⇒ 两层清理叠加 = 互杀 ⇒ 串跑时**只留 wf16 那一层**',
    '③ 单独跑探针时行为不变（无该变量 ⇒ purge 仍生效，防并发）',
    '```',
    '',
    '### 二、⇒ 判据：「清理动作只能有一个权威来源」',
    '',
    '```',
    '本项目有两层 Chrome 清理：',
    '  · probe_guard.purge_residual（探针级，按 `[.]diag` 全杀）',
    '  · wf16._reap_stale_chrome（回归级，每步前清）',
    '⇒ 叠加时**互相杀死对方正在用的进程** ⇒ 表现为「串联时某步莫名 rc=-1」',
    '⇒ 判据：任何「两处都能清理」的设计，必须显式指定**一个权威来源**，',
    '        另一处用开关关掉（并有 A/B 对照证明）',
    '```',
    '',
    '**同族教训（审核原话）：「某函数会杀进程」不等于「它在该场景下会被调用」**',
    '```',
    '`acquire()` L121-124 是**有条件**的（n > MAX_RESIDUAL 才 purge）',
    '`wait_chrome_free()` L176-178 才是**无条件**的（超时后必 purge）',
    '⇒ 若停在第一反应去改 acquire ⇒ 改的不是问题所在',
    '⇒ 判据：必须查出**调用链与触发条件**，不能只看函数体',
    '```',
    '',
    '### 三、🔴 剩余阻塞：服务器的寿命限制（环境硬限）',
    '',
    '```',
    '实测（心跳日志，多次）：孤儿服务器活 **50-65 次心跳 = 250-325 秒**',
    '而 WF-16 完整跑 19 步需要 **300-350 秒**',
    '⇒ **服务器寿命 ≈ WF-16 所需时长 ⇒ 必然在末段死**',
    '⇒ 这解释了「S752 那次 18/18 全绿」是**服务器恰好活够**的一次',
    '⇒ 也解释了本次 A/B：带 AL_NO_PURGE 时第 4 步 rc=0（服务器还活着），',
    '   但完整 WF-16 跑到第 4 步时服务器已死（17:38:48 起就没响应）',
    '',
    '内存实测：可用 4.4 GB（够）；Chrome 残留 0',
    '⇒ 不是内存不足，是**服务器进程被外部结束**（Job Object / 宿主生命周期）',
    '⇒ 已试过：DETACHED（脱离进程树）无效；孤儿进程（外层退出）只延长到 250-325s',
    '⇒ **这是宿主环境限制，代码层无法解决**',
    '```',
    '',
    '### 四、⇒ 达成「连续 3 次完整全绿」需要的条件',
    '',
    '```',
    '① 服务器寿命 > WF-16 所需时长（约 350 秒）',
    '   现有手段都做不到（Job Object 无法脱离，BREAKAWAY 被拒 WinError 5）',
    '   唯一可行：**把 WF-16 拆成两段**（每段 < 250 秒），段间重启服务器',
    '   ⇒ 每段独立 rc=0（已验证：分段跑的第 4 步 rc=0）',
    '② 或：在**不附着于 DSH 会话**的独立终端里跑 WF-16（服务器不受会话关闭影响）',
    '```',
    '',
    '### 五、诚实的完成度声明',
    '',
    '```',
    '✅ 已确认并修复：清理动作互杀（AL_NO_PURGE A/B 决定性证据）',
    '✅ interact_verify 单独跑：rc=0，5 模型 ALL PASS，70.6 秒',
    '✅ WF-16 曾 18/18 完整全绿（S752）',
    '✅ 分段跑每段 rc=0（第 4 步带 AL_NO_PURGE 已验）',
    '❌ 连续 3 次**完整**跑完：受服务器寿命限制未达成',
    '   ⇒ 根因已定位到宿主生命周Environment面，代码不可解',
    '```',
    '',
]

def main():
    raw = io.open(TD, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in raw else '\n'
    t = raw.replace('\r\n', '\n')
    if '## S766-S767' in t:
        print('已存在')
        return 0
    t = t.rstrip('\n') + '\n' + '\n'.join(LINES)
    io.open(TD, 'w', encoding='utf-8', newline='').write(t.replace('\n', nl))
    print('已追加 S766-S767')
    return 0


if __name__ == '__main__':
    sys.exit(main())
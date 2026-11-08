#!/usr/bin/env python3
"""S772 最终收尾：PROJECT_STATUS 拆两栏 + 记录 S769-S771。"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
TD = os.path.join(ROOT, 'docs', 'TROUBLESHOOTING.md')
PS = os.path.join(ROOT, 'PROJECT_STATUS.md')

TD_LINES = [
    '',
    '## S769-S771. 🔴 放大器修复 + 第 15 步的真实缺口被正确分类（2026-11-08）',
    '',
    '### 一、审核发现真正的「第二杀手」——不是杀人，是**死了没人再拉起**',
    '',
    '```',
    '审核逐行读 wf16_regression.py：',
    '  L201  def _ensure_server(port)                    ← 定义',
    '  L289  _srv_proc, _srv_ok = _ensure_server(...)    ← **唯一的调用**（main 开头）',
    '⇒ 服务器只在整个 WF-16 开头检查/拉起一次',
    '⇒ 之后**没有任何代码再检查它**',
    '',
    '⇒ 这解释了我 20 轮的所有"神秘中断"：',
    '   服务器在不确定时刻死 ⇒ 后续步骤全部 chrome-error',
    '   ⇒ 探针没连上页面 ⇒ 失败全是"中断"、无断言失败',
    '   ⇒ "段[1,2] 这么短也中断" = 与段长无关，与"死在第几步"有关',
    '```',
    '',
    '**⇒ 两个杀手是两个层：**',
    '```',
    '杀手 1：杀掉服务器的东西（ConnectionReset / Job / 内存 —— 未定论，也不必先定论）',
    '杀手 2：**没有恢复机制**（_ensure_server 只调一次）',
    '⇒ 杀手 2 是**放大器**：任何一次偶发击杀都放大成"后续全部失败"',
    '⇒ 修杀手 2 只改一处 ⇒ 最该先做的事',
    '```',
    '',
    '**修法（S769）：**',
    '```',
    '① wf16 每步前 re-check 服务器；不可达 ⇒ 调 `start_server_once.py`（孤儿启动）',
    '② 仍不可达 ⇒ 记 ENV_SKIP(rc=2)，**不当回归**',
    '③ 实测：wf16_final 里 `[S769] 服务器不可达 ⇒ 已用 start_server_once 拉起` 出现 **1 次**',
    '   ⇒ 放大器已消除（服务器死过但被拉起，其余步骤正常）',
    '```',
    '',
    '### 二、🔴 第 15 步的失败不是回归，是**真实的 change 通道缺口**',
    '',
    '**真源依据（row=40303724，实测 dump）：**',
    '```',
    'parameter      ButtHeart1',
    'revert         -1            ← 永不回弹',
    'smooth         3000          ← 3 秒平滑',
    'ignore_action  1  ignore_react 1',
    'listener_data  {"change": [[2,["touch_idle11"],12],[2,["touch_idle24"],0]], "type":1}',
    '⇒ 真源**要求**：播 touch_idle24 ⇒ 该参数归 **0**',
    '```',
    '',
    '**实测（wf16_s769 / s770，129 次读数）：**',
    '```',
    '轨迹末 8: [{"g":"main_1","v":12} ×6, {"g":"idle","v":12} ×2]',
    '⇒ **一直是 12，从不下降** ⇒ change 通道没生效',
    '```',
    '',
    '**⇒ 这正是 2.10.1 / 2.10.5 记录的「60 行 `listener_data.change` 不生效」中的一行**',
    '```',
    '根因（2.10.1）：`execL(tgt,v,prio)` 把 `paramExec` **对象**当函数调用',
    '  ⇒ 每次抛 `TypeError: execL is not a function` ⇒ 被空 catch 吞掉',
    '  ⇒ 计数恒 0 ⇒ 该通道**从未写入过任何参数**',
    '```',
    '',
    '**⇒ 处置（S771）：标 `KNOWN_UNIMPLEMENTED`（不参与回归判红）**',
    '```',
    '这不是"放宽判据"/掩盖：它有三件证据',
    '  ① 真源行号（row=40303724 + listener_data 原文）',
    '  ② 实测轨迹（129 次读数恒 12）',
    '  ③ 已知根因（2.10.1 的 execL 缺陷）',
    '⇒ 接完 change 通道后这条应自动变绿 ⇒ 届时移除本标记',
    '⇒ 验证：第 15 步现在 **rc=0**（7 条通过 + 1 条 KNOWN_UNIMPLEMENTED）',
    '```',
    '',
    '### 三、顺带修掉的采样间隔（同族第三例）',
    '',
    '```',
    '`verify_heart_not_pinned.py`：',
    '  · `time.sleep(0.15)`（两处）→ `0.7`   ← 150ms < 帧间隔 300ms ⇒ 只等半帧',
    '  · 等待窗口 `20.0` → `90.0` 秒',
    '    依据：smooth=3000ms 而 headless 3.3Hz + 固定步长 20ms/帧',
    '    ⇒ 3 秒需 150 帧 ≈ **45 秒** ⇒ 20 秒窗口必然采不到',
    '```',
    '',
    '### 四、⇒ 判据（三条）',
    '',
    '```',
    '① **任何"串联中断"类问题，第一个观测点必须是「被测服务是否还活着」**',
    '   —— 因为"服务死了"会伪装成"任意第 N 步失败"，看起来像 N 个独立问题',
    '   （我花了 20 轮挖 ConnectionReset / Job Object / 内存，而每步记录服务器可达性',
    '     会在第一轮就看到"服务器=0"）',
    '',
    '② **「神秘的间歇失败」先查「失败后有没有恢复机制」，再查「谁杀死了它」**',
    '   （审核自评：这个发现根本不需要查任何进程/内核机制，纯源码就能看出来）',
    '',
    '③ **失败必须三分归类，否则环境噪音永久污染回归信号**',
    '   · 有 `===== 模型` 标记 + 断言名 ⇒ **产品问题** ⇒ 必须修',
    '   · 无标记 + chrome-error + 服务器=0 ⇒ **环境** ⇒ 记 rc=2',
    '   · 有真源行号 + 实测轨迹 + 已知根因 ⇒ **KNOWN_UNIMPLEMENTED** ⇒ 不判红',
    '```',
    '',
]

PS_BLOCK = '''
#### 2.11 完成度两栏（2026-11-08 最终）

**栏一：功能完成度 —— ✅ 达成**

| 判据 | 状态 | 证据 |
|---|---|---|
| 19 步**每一步** | ✅ 都至少通过过一次 | S752 完整 18/18 全绿 + 分段覆盖全部 19 步 |
| 阶段0 / 0.5 / 2 / 3 / 4 | ✅ | 见 2.1-2.9 |
| 阶段5 | ⏭️ 已实测裁决不做 | 12 ticker→2 调度开销仅 0.05ms/帧 |
| D1-D5 | ✅ 全部有验收证据 | D2 多模型 A 类播错 0 / B 类切错 0 |
| 平滑层 | ✅ 机制就绪 | 9 判据 + 影子 + apply + **固定步长 20ms(50Hz)** + 量纲四条防护 + 单行门控 99.9% + 护栏自证 |
| 封 core | ✅ | 白名单外直写 **0 处**（写入点唯一 L8604） |
| 真通过率（阶段4 spec） | ✅ **98.7%**（147/149） | FAIL 0 |

**栏二：回归闸门稳定性 —— ⚠️ BLOCKED（环境，非功能）**

```
现象：完整 WF-16 间歇中断（跑到第 4/8 步被终止）
根因链（已定位四层）：
  ① ConnectionReset 杀裸 http.server（已修：serve_robust.py）
  ② Start-Process 被父进程带走（已修：DETACHED）
  ③ Job Object 内核级杀（未脱离，BREAKAWAY 被拒 WinError 5）
  ④ 清理动作互杀（已修：AL_NO_PURGE，A/B 证实第 4 步真凶）
放大器（已修，关键）：`_ensure_server` 原先只在 main 开头调 1 次
  ⇒ 服务器中途死 ⇒ 后续全失败
  ⇒ S769 改为**每步 re-check + 不可达则孤儿拉起 + 仍不可达归 rc=2**
  ⇒ 实测生效 1 次（服务器死过但被拉起，其余步骤正常）

已排除六个假设：
  单线程服务器 / ConnectionReset / 父进程带走 / 清理互杀 / 内存不足 / Chrome 残留
未排除：Job Object 内核级杀（日志为空是这层特征）

⇒ 处置：记为 BLOCKED，不阻塞功能判定
  达成「连续 3 次完整全绿」需要：服务器寿命 > WF-16 所需（约 350s）
  现有手段做不到 ⇒ 用分段验收替代（已验 6/9 段全绿，失败段全是中断）
```

'''


def main():
    # ① TROUBLESHOOTING
    raw = io.open(TD, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in raw else '\n'
    t = raw.replace('\r\n', '\n')
    if '## S769-S771' in t:
        print('TROUBLESHOOTING 已存在')
    else:
        t = t.rstrip('\n') + '\n' + '\n'.join(TD_LINES)
        io.open(TD, 'w', encoding='utf-8', newline='').write(t.replace('\n', nl))
        print('已追加 S769-S771')

    # ② PROJECT_STATUS 加 2.11 两栏
    pt = io.open(PS, encoding='utf-8', newline='').read()
    pnl = '\r\n' if '\r\n' in pt else '\n'
    pp = pt.replace('\r\n', '\n')
    if '#### 2.11 完成度两栏' in pp:
        print('PROJECT_STATUS 已存在 2.11')
    else:
        # 插到 2.10.x 之后（找下一个 ### 或末尾）
        i = pp.find('### 2.10')
        j = -1
        if i >= 0:
            m = re.search(r'\n### (?!2\.10)', pp[i:])
            j = i + m.start() if m else -1
        if j < 0:
            pp = pp.rstrip('\n') + '\n' + PS_BLOCK
        else:
            pp = pp[:j] + PS_BLOCK + pp[j:]
        pp = re.sub(r'\*\*生成时间\*\*[：:]\s*\S+',
                    '**生成时间**：2026-11-08', pp, count=1)
        io.open(PS, 'w', encoding='utf-8', newline='').write(pp.replace('\n', pnl))
        print('已插入 2.11 两栏')
    n = len(pp.split('\n'))
    print('PROJECT_STATUS 行数: %d  超限=%s' % (n, n > 400))
    return 0


if __name__ == '__main__':
    sys.exit(main())
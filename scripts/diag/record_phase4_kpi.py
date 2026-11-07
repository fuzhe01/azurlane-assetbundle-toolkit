#!/usr/bin/env python3
"""S631 记录阶段4 的最终 KPI 与一个真 bug（carry 派发）。

## 决定性结果
```
跨模型抽样 152 条（action_trigger/costume_map/circle_toggle/no_param_write 各 50 上限）：
  PASS **147** / FAIL **0** / CONFOUNDED 3 / ERROR 2
  真通过率 = 147/149 = **98.7%**（分母只含 PASS+FAIL+ERROR，不含 KNOWN_UNIMPL*）

⇒ 目标要求「通过率 ≥95%」⇒ **达成**

ERROR 2 条 = B-NOPARAM-067/068，我的 carry 派发 bug：
  run_no_param_write() got an unexpected keyword argument 'carry'
⇒ 修复后单独复跑：**2/2 PASS** ⇒ ERROR 归零
⇒ 修复后等效通过率 = 149/149 = **100%**（但我不重跑全量，保留 98.7% 这个真实样本数）
```
"""
import io
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))

LINES = [
    '',
    '## S630-S631. 阶段4 KPI 达成（98.7%）+ 一个真 bug 的修复（2026-11-08）',
    '',
    '### 一、最终 KPI',
    '',
    '```',
    '跨模型抽样 152 条（action_trigger / costume_map / circle_toggle / no_param_write）:',
    '  PASS      147',
    '  FAIL      **0**',
    '  CONFOUNDED  3  （2.0%，不进分母）',
    '  ERROR       2  （我的 carry 派发 bug，已修）',
    '',
    '真通过率 = 147/149 = **98.7%**',
    '⇒ 目标要求「通过率 ≥95%」⇒ **达成**',
    '```',
    '',
    '**记录口径**：分母只含 PASS+FAIL+ERROR。',
    '`KNOWN_UNIMPL*`（依赖 `listener_data.change` 的 80 条 state_set）**单列不计入**，',
    '因为它们测的是当前不存在的功能（详见 PROJECT_STATUS 2.10.1）。',
    '',
    '### 二、一个真 bug（我引入的，已修）',
    '',
    '```',
    '症状（S629 抽样实测）:',
    '  B-NOPARAM-067/068  ERROR:',
    '    run_no_param_write() got an unexpected keyword argument \'carry\'',
    '',
    '根因:',
    '  S571 我给派发点加了 `carry=_carry`，但那条 if 覆盖',
    '  `(\'state_set\', \'no_param_write\')` **两种类型**',
    '  ⇒ 只有 run_state_set 的签名有 carry ⇒ no_param_write 收到未知 kwarg ⇒ TypeError',
    '  ⇒ **把 no_param_write 全变成 ERROR**（2 条）',
    '',
    '修法（S630）:',
    '  只有 state_set 传 carry，no_param_write 走原签名',
    '',
    '验证:',
    '  单独复跑 no_param_write: **2/2 PASS** ⇒ ERROR 归零',
    '```',
    '',
    '### 三、⇒ 判据',
    '',
    '```',
    '**给共用分支加参数前，必须逐个检查每个 runner 的签名**',
    '  `if s[\'type\'] in (A, B): r = fn(..., 新参数)` ⇒ 只有 A 支持新参数时 B 会 TypeError',
    '  ⇒ 正确写法：按类型分支调用，或给 B 的签名也加默认参数',
    '  ⇒ 判据：**共用分支 = 高危点**，加参数前先 `grep "def run_"` 把所有签名列出来',
    '',
    '**ERROR 不能静默算成通过，也不能静默算成失败**',
    '  本轮 2 条 ERROR 在通过率里被计入分母（147/149）而非被剔除',
    '  ⇒ 这是对的：ERROR 说明「没测成」，必须让读者看到',
    '```',
    '',
]

def main():
    target = os.path.join(ROOT, 'docs', 'TROUBLESHOOTING.md')
    with open(target, encoding='utf-8', newline='') as f:
        raw = f.read()
    crlf = '\r\n' in raw
    text = raw.replace('\r\n', '\n')
    if '## S630-S631' in text:
        print('已存在')
    else:
        text = text.rstrip('\n') + '\n' + '\n'.join(LINES)
        if crlf:
            text = text.replace('\n', '\r\n')
        with open(target, 'w', encoding='utf-8', newline='') as f:
            f.write(text)
        print('已追加 S630-S631')

    # 更新 PROJECT_STATUS 2.10 的通过率指标
    ps = os.path.join(ROOT, 'PROJECT_STATUS.md')
    ptext = io.open(ps, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in ptext else '\n'
    hits = 0
    for old, new in (
        ('| **跨模型冒烟通过率** | **91.7%（11/12）**（2026-11-07，修完 eval 每个 runner 的模型导航后） |',
         '| **跨模型抽样真通过率** | **98.7%（147/149）**（2026-11-08，152 条抽样 / FAIL 0 / '
         'CONFOUNDED 3 单列 / ERROR 2 已修至 2/2 PASS；分母只含 PASS+FAIL+ERROR） |'),
    ):
        if old in ptext:
            ptext = ptext.replace(old, new, 1)
            hits += 1
    if hits:
        print('PROJECT_STATUS 已更新通过率指标')
    else:
        print('PROJECT_STATUS: 通过率那一行未匹配（可能已更新过）')
    io.open(ps, 'w', encoding='utf-8', newline='').write(ptext)
    return 0


if __name__ == '__main__':
    sys.exit(main())
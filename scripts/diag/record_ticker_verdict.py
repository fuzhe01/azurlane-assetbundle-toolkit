#!/usr/bin/env python3
"""S629 把「12 ticker→2」的**实测裁决**写进文档与 PROJECT_STATUS。

## 决定性实测（S628，PIXI 6.5.2 的 `_head` 链表逐个计时，18 帧）
```
[ 2] anon（Live2D 主更新）  平均 **8.517 ms**  最大 12.5  合计 153.3
[ 9]                        平均 0.206 ms
[ 6]                        平均 0.094 ms
[ 3] stateTick              平均 0.089 ms
[ 0]                        平均 0.061 ms
[11]                        平均 0.017 ms
[ 5] [10]                   平均 0.011 / 0.006 ms
[ 1][4][7][8]               合计 **0.0 ms**
⇒ 11 个轻量回调合计 **仅 0.48 ms/帧**
⇒ 调度开销 = 整帧 9.05 - 回调合计 9.00 = **0.05 ms**
```

**⇒ 结论（有实测支撑，不再是推理）：**
```
「12 ticker→2」全部做完最多省 **0.05 ms/帧**（占 9.05 ms 的 **0.55%**）
⇒ 收益可忽略；风险是合并会打乱执行顺序
   （顺序已由 §311 的 beforeModelUpdate / afterMotionUpdate 语义锁定）
⇒ **记为「已评估·不做」**

真瓶颈是 [2] 号回调 **8.517 ms**（Live2D model.update，占 94%）
⇒ 要优化性能应优化**它**（但那是 vendor 内部 core.update，不在本项目范围）
```

## 为什么不能再用旧推理
```
§537 我用的是「单实例 Chrome 仅 13.5% 单核」⇒ 那是**整机占比**
⇒ 推导不出「12 个回调 vs 2 个回调」的差别
⇒ 必须直接量每个回调的耗时 ⇒ 本轮 S628 做到了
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
    '## S625-S629. 阶段5「12 ticker→2」的**实测裁决：已评估·不做**（2026-11-08）',
    '',
    '### 一、决定性实测（PIXI 6.5.2，遍历 `_head` 链表逐个计时，18 帧）',
    '',
    '| 回调 | priority | 平均 ms | 最大 ms | 18 帧合计 ms |',
    '|---|---|---|---|---|',
    '| **[2] anon（Live2D 主更新）** | -25 | **8.517** | 12.5 | 153.3 |',
    '| [9] anon | -25 | 0.206 | 1.0 | 3.7 |',
    '| [6] anon | -25 | 0.094 | 0.6 | 1.7 |',
    '| [3] stateTick | -25 | 0.089 | 0.2 | 1.6 |',
    '| [0] anon | 0 | 0.061 | 0.1 | 1.1 |',
    '| [11] anon | -50 | 0.017 | 0.1 | 0.3 |',
    '| [5] anon | -25 | 0.011 | 0.1 | 0.2 |',
    '| [10] anon | -25 | 0.006 | 0.1 | 0.1 |',
    '| [1] [4] [7] [8] | -25 / 0 | 0 | 0 | 0 |',
    '',
    '```',
    '11 个轻量回调合计 = 3.7+1.7+1.6+1.1+0.3+0.2+0.1+0+0+0+0 = 8.7 ms / 18 帧',
    '                                                    ⇒ 0.48 ms/帧',
    '整帧 ticker.update 平均 = 9.050 ms',
    '调度开销 = 9.050 - 9.000 = **0.050 ms**',
    '```',
    '',
    '### 二、结论',
    '',
    '```',
    '「12 ticker→2」全部做完最多省 0.05 ms/帧 = 整帧的 **0.55%**',
    '⇒ 收益可忽略',
    '⇒ 风险是合并会打乱执行顺序',
    '   （顺序已由 §311 的 beforeModelUpdate / afterMotionUpdate 语义锁定）',
    '⇒ 记为「**已评估·不做**」',
    '',
    '真瓶颈是 [2] 号回调 **8.517 ms**（占 94%）—— 那是 vendor 内部 core.update，',
    '不在本项目可优化范围（§537 已实测单实例仅占 13.5% 单核 / 0.6% 整机）',
    '```',
    '',
    '### 三、为什么必须实测（推翻我自己的旧推理）',
    '',
    '```',
    '§537 我用的是「单实例 Chrome 仅 13.5% 单核」⇒ 那是整机占比，',
    '      推导不出「12 个回调 vs 2 个回调」的差别',
    '⇒ 本轮 S628 直接量每个回调的耗时，才发现 11 个轻量回调加起来只有 0.48 ms',
    '⇒ 判据：**「某个数量多所以要合并」这种判断，必须用逐项实测支撑**',
    '       不能拿「总量占比」或「单实例占比」来推',
    '```',
    '',
    '### 四、踩坑（探针侧）',
    '',
    '```',
    'S626 用 `T._listeners` ⇒ 拿到 \'no-listeners\'',
    '⇒ PIXI **6.5.2** 的 Ticker 内部字段是 `_head`（TickerListener 链表头），',
    '  不是 `_listeners`；每个节点有 `.fn` / `.context` / `.next` / `.priority`',
    '⇒ 判据：**遍历 PIXI 内部结构前先枚举 `Object.keys` 打印下划线字段**，',
    '       不要凭记忆猜字段名（v5 / v6 / v7 三套都不一样）',
    '```',
    '',
]

def main():
    target = os.path.join(ROOT, 'docs', 'TROUBLESHOOTING.md')
    with open(target, encoding='utf-8', newline='') as f:
        raw = f.read()
    crlf = '\r\n' in raw
    text = raw.replace('\r\n', '\n')
    if '## S625-S629' in text:
        print('TROUBLESHOOTING 已存在')
    else:
        text = text.rstrip('\n') + '\n' + '\n'.join(LINES)
        if crlf:
            text = text.replace('\n', '\r\n')
        with open(target, 'w', encoding='utf-8', newline='') as f:
            f.write(text)
        print('已追加 S625-S629')

    # 更新 PROJECT_STATUS 的阶段5 记法
    ps = os.path.join(ROOT, 'PROJECT_STATUS.md')
    ptext = io.open(ps, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in ptext else '\n'
    found = False
    for old, new in (
        ('| 12 ticker→2 | ⏭️ **已评估·不做** |',
         '| 12 ticker→2 | ⏭️ **已评估·不做（S628 实测：调度开销仅 0.05 ms/帧=0.55%，'
         '11 个轻量回调合计 0.48 ms/帧；真瓶颈是 Live2D 主更新 8.517 ms）** |'),
    ):
        if old in ptext:
            ptext = ptext.replace(old, new, 1)
            found = True
            print('PROJECT_STATUS 已更新阶段5 记法')
    if not found:
        print('PROJECT_STATUS: 未找到阶段5 那一行（可能已改或不存在）')
    io.open(ps, 'w', encoding='utf-8', newline='').write(ptext)
    return 0


if __name__ == '__main__':
    sys.exit(main())
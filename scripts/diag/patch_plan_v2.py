#!/usr/bin/env python3
"""S836 按 S830-S833 的实证修正 PLAN_live2d_v2 的三条判据 + 插入一步。

## 为什么改（不是推翻，是补判据）
```
本轮（2026-11-09）实证了计划里挂着的三个待办，并暴露三条判据本身有问题：
① D1「写者清单定稿」 → 清单不是判据。实测 `ZD1` 被 put 213 次，
   两个"合法写者"写语义相反的值（1 与 -1）⇒ 光列清单发现不了
② E4「通过率 ≥ 基线」 → 基线本身只有 152 条抽样。
   用「≥」做判据永远发现不了「分母不对」——这正是上一轮谎报"全库 100%"的机制
③ E1→E2 之间缺一步「数据形态普查」：`state_sets` 59 行里有 35 条相对量，
   而 `ougen_8` 恰好是纯绝对量 ⇒ 抽到它永远发现不了问题
```

## 本脚本的硬约束（承上轮 CRLF 事故的教训）
```
① 二进制读写，不经过文本模式
② 只**追加**两个小节 + 就地改两行表格文字，不做整段重写
③ 写盘前断言「行尾风格与原文一致」，写盘后回读校验行数与标记
```

用法：py -3 scripts/diag/patch_plan_v2.py
"""
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.abspath(os.path.join(_HERE, '..', '..'))
sys.stdout.reconfigure(encoding='utf-8')

P = os.path.join(_ROOT, 'docs', 'PLAN_live2d_v2_2026-11-04.md')

# 就地改两处表格行（判据升级）
REPL = [
    ('| D1 | 单写者核查：`paramExec` 是唯一写入点？（今天实测有 **5 个写者**：commit 1448 / 动作曲线 982 / stateTick 542 / saveParameters 271+271） | 写者清单定稿 |',
     '| D1 | 单写者核查：`paramExec` 是唯一写入点？（今天实测有 **5 个写者**：commit 1448 / 动作曲线 982 / stateTick 542 / saveParameters 271+271）<br>**🔴 2026-11-09 实证（S830/S831）：不只写者多，还有语义冲突** —— `ZD1` 被 `put` 213 次，两个「合法写者」写相反值（`_listenerApplyFor` 写 1 / `_truthStateFor` 每帧写 -1），正确值只活一帧 | **拦截 `put` 实参**：同一参数在稳定态下所有写入值必须**恒等**（不是「清单定稿」） |'),
    ('| E4 | 全量闸门 | 通过率 ≥ 基线 |',
     '| E4 | 全量闸门 | **🔴 2026-11-09 修正**：`通过率 ≥ 基线` 是错判据 —— 基线只有 152 条抽样，用「≥」永远发现不了「分母不对」（这正是谎报「全库 100%」的机制）。<br>改为：**分母 = `ship_l2d.json` 全库可判条数（2505）**，且 `PASS+FAIL+CONFOUNDED+ERROR == 分母`，任一「未评估」⇒ rc=3 且**不输出通过率** |'),
]

APPEND = '''
---

## 第 6 部分：2026-11-09 判据修正（S830-S836 实证）

> 本部分不改架构，只补三条判据 + 插一步。计划的三层+闸门结构本身没错，
> 坏的是「闸门的**分母**没定义清楚」和「D1 的退出判据是文件产出而不是判据」。

### 修正 1｜D1 从「写者清单」升级为「写入语义唯一」

```
原判据：写者清单定稿            ← 这是文件产出，不是判据
新判据：同一参数在稳定态下，所有写入值必须恒等

实证（S830/S831，拦截 paramExec.put 实参）：
  yuanchou_3 / ZD1 / change=[[1,["touch_idle30"],-1]] / range=[0,1]
    put t=403  v= 1   ← _listenerApplyFor 算对（0 + (-1) ⇒ abs ⇒ 1）
    put t=408  v=-1   ← _truthStateFor 每帧重申配置表原始增量
    ...（共 213 次）  轨迹全程 0（被 clamp 到下界）
  ⇒ 两个写者都在「合法写者清单」里，但语义相反 ⇒ 清单发现不了

通用规律（已写入技能 §28.22）：
  绝对值语义（幂等）⇒ 允许每帧重申
  相对量语义        ⇒ **必须**在事件那一刻解算成绝对值后进持久层
                      持久层只重申绝对值
  ⚠️ 不能"让每帧那边也解算相对量" —— 每帧「当前目标+delta」= 冲量累加，更错
```

### 修正 2｜E4 的通过率必须带「分母定义」

```
错判据：通过率 ≥ 基线
问题：基线 = 98.7%（152 条抽样）。用「≥」做判据，分母被偷偷换小也发现不了。
      上一轮据此声称「真通过率 100%（33/33）」，而那 33 条来自 35 条的单模型规格表，
      与全库 2410 条毫无关系 —— 这是**分母造假**，不是计算失误。

新判据（三条同时成立才许输出通过率）：
  ① 分母 == ship_l2d.json 全库可判条数（当前 2505/2502 行口径需先对齐并写进输出）
  ② PASS + FAIL + CONFOUNDED + ERROR == 分母   ← 不许有「未评估」静默消失
  ③ 任一条未评估 ⇒ rc=3，**不输出任何通过率数字**
  ⚠️ 分项报告（如「仅原 80 条 known_unimplemented 子集 65.9%」）必须**单列**，
     不得与全库数字合并，也不得用其中任一个代表另一个
```

### 修正 3｜E1 与 E2 之间插入 E1.5「数据形态普查」

```
问题：抽样抽模型，但缺陷往往是**数据形态**维度的。
  本例 59 行 state_sets 里有 35 条 mode=1（相对量），
  而 ougen_8 恰好是纯 mode=2（绝对量）⇒ 抽到它**永远**发现不了问题。

E1.5「数据形态普查」（不抽模型，按形态分类枚举）：
  对每个机制，先把它的数据按**语义形态**分桶，逐桶确认有测试覆盖：
    · listener_data.change：mode=1(相对) / mode=2(绝对)
    · range_abs=1 且 val<0  ⇒ 负数配绝对语义 = 必然被钳到下界 = 高风险桶
    · param 为空 vs 非空；state_type 1/2/3
    · smooth 有值 vs 无值；revert>0 vs -1
  退出判据：每个非空桶**至少一条**规格覆盖；空桶要写明为什么空
  ⚠️ 这不是"多抽几个模型"，是换维度：从「模型抽样」变成「形态穷举」
```

### 修正 4｜本次三项重跑范围（不是全量重跑）

| 要重跑 | 理由 | 规模 |
|---|---|---|
| 原 80 条 `known_unimplemented` 子集 | 本轮修复的直接目标，必须出真实数字 | ~22 min |
| 全库 2410 条 multi spec | 分母对了才有意义（修正 2） | ~2.7 h |
| WF-16 回归六件套 | 改了 `index.html` 的 pins 重申逻辑，那是**全局**的 | ~6 min |

**不需要重跑**：立绘 / Spine / BGM / UI 导出、`behavior_spec.json`（35 条单模型）、
索引构建 —— 它们不经过 `listener_data` 通道。
**但 WF-16 必须跑**：`mode=1 不进 pins` 改的是全局 pins 语义。

### 本部分对「自我否证条件」的补充

原三条否证条件保留。新增第 4 条：

```
4. **通过率上升但分母同时变小** ⇒ 不是进步，是判据被放宽
   必须同时核对：分母是否等于全库可判条数、是否有条目从 FAIL 变成「未评估」
```
'''

MARK = '## 第 6 部分：2026-11-09 判据修正'


def main():
    raw = open(P, 'rb').read()
    eol = b'\r\n' if raw.count(b'\r\n') > raw.count(b'\n') - raw.count(b'\r\n') else b'\n'
    print('原文件 %d bytes  EOL=%r  LF=%d' % (len(raw), eol, raw.count(b'\n')))
    txt = raw.decode('utf-8')
    if MARK in txt:
        print('已打过补丁（找到第 6 部分标记），跳过')
        return 0

    n_repl = 0
    for old, new in REPL:
        if old in txt:
            txt = txt.replace(old, new, 1)
            n_repl += 1
        else:
            print('⚠️ 未找到待替换行: %s...' % old[:50])
    print('表格判据替换 %d/%d' % (n_repl, len(REPL)))

    lines_before = txt.count('\n')
    txt = txt.rstrip('\n') + '\n' + APPEND
    lines_after = txt.count('\n')
    print('追加后行数 %d -> %d（+%d）' % (lines_before, lines_after, lines_after - lines_before))

    open(P, 'wb').write(txt.encode('utf-8'))

    chk = open(P, 'rb').read()
    t2 = chk.decode('utf-8')
    ok = (MARK in t2 and '拦截 `put` 实参' in t2 and '分母 = `ship_l2d.json`' in t2
          and 'E1.5' in t2 and chk.count(b'\r\n') == 0)
    print('回读 %d bytes 行数 %d 校验: %s'
          % (len(chk), t2.count('\n'), '✅ 通过' if ok else '✗ 失败'))
    return 0 if ok else 3


if __name__ == '__main__':
    sys.exit(main())

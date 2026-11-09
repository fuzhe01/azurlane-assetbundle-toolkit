#!/usr/bin/env python3
"""S834 就地更新 PROJECT_STATUS.md 第 2.10.5 节 + 两处 98.7% 口径。

## 为什么用行号而不是字符串搜替
```
上一轮用 `open(p,'w')` 写回，Python 文本模式把 CRLF 转成 LF，
再被我"修"一次就变成行数翻倍（375 → 722），文档结构损坏，只能 git checkout 恢复。
⇒ 本脚本三条硬约束：
  ① 全程二进制读写（`rb` / `wb`），不经过文本模式
  ② 按**行号区间**切片替换，不做全文 replace
  ③ 写盘前断言「原有总行数 - 被替换行数 + 新增行数 == 新总行数」，写盘后再回读校验
```

用法：py -3 scripts/diag/update_status_2_10_5.py
"""
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.abspath(os.path.join(_HERE, '..', '..'))
sys.stdout.reconfigure(encoding='utf-8')

P = os.path.join(_ROOT, 'PROJECT_STATUS.md')
# ⚠️ 本仓库的 PROJECT_STATUS.md 行分隔符是 **`\r\r\n`**（不是 `\r\n`）：
#    HEAD 版本实测 bytes 42574 / CRLF 375 / CRCRLF 360 / bare CR 735
#    ⇒ 用 `\r\n` 切分会让每行末尾残留一个 `\r`，字符串相等比较全部失败。
#    本脚本按真实分隔符切分，写回也用同一个分隔符，绝不归一（归一会产生 360 行噪声 diff）。
SEP = b'\r\r\n'
CRLF = SEP

NEW_2105 = '''#### 2.10.5 `listener_data.change` 通道：四层缺陷已全修，相对语义 ✅（S810-S833）

**① 四层缺陷与修复（每层都由拦截 `put` 实测判定，详见 TROUBLESHOOTING §S810-S815 / §S830-S833）**

| 层 | 缺陷 | 修法 | 判据证据 |
|---|---|---|---|
| L1 | `execL(tgt,v,prio)` 把 paramExec **对象当函数调** ⇒ `TypeError` 被空 catch 吞 ⇒ 计数恒 0 ⇒ **60 行从未写入** | 改 `execL.put(...)` + 失败走 `__l2ErrRec` | S810 计数 0→递增 |
| L2 | `state_sets` 用 **norm 后的键** 查 **原始键**表 ⇒ 永远 `undefined` ⇒ 目标参数名解析失败 | 遍历键 + norm 比较（三级 fallback） | S812 `hitsN:1 / writesN:0` → 能解析 |
| L3 | 通道 1（`ON_ACTION_PLAY`）被 `if(idleSet.has(g))` 包住 ⇒ 只有播待机组才发 ⇒ **42 行 type=1 收不到事件** | 移到 idleSet 判断之外；通道 3 保留在内 | S814 手动调 ret:true 但 play 后计数仍 0 → 定位到分支 |
| L4 | ①`getParameterValueByIndex(tgt)` **传名称不传索引** ⇒ `NaN` ⇒ 读 0 ⇒ 所有 `mode=1` 退化成绝对；②导出丢 `mode`（33% 条目）；③两个写者互相打架 | ①传索引 `i`；②导出 `state_modes`；③`mode=1` 不进 pins、由 `_listenerApplyFor` 写回解算值 | S828 put 实参 `v=0`→`v=7`；S830 put 213 次中正确值仅 1 次；S833 A 类 4/4 |

**② 验收数字（2026-11-09，`scripts/diag/verify_s832_relative.py`）**
```
A 相对语义     4/4 ✅  yuanchou_3/ZD1→1  nabulesi_2/touch_drag10→50
                        ankeleiqi_4/touch_drag9→10  beilaosenlin_2/dxbz4→1
B 绝对回归     1/2     ButtHeart1→0 ✅；→12 ❌ **非缺陷**（touch_idle11 与 idle
                        的曲线都驱动它 ⇒ §312「曲线驱动就让路」是设计行为，修前 put 也是 2 次）
C 阴性对照     ✅      不触发时 ZD1 停在 0（非无条件写死）
D 数据结构     ✅      59 行 state_modes 与 state_sets 键集完全一致；mode {1:83, 2:85}
```

**③ 全库 spec 通过率（如实口径，不接受合并成一个数）**
```
仅「原 80 条 known_unimplemented」子集：  65.9%（29/44 可判；PASS29/FAIL15/CONFOUNDED31/ERROR5）
  ⇒ 这是**修好后才暴露的下一层**，不是回归。分母只有 80，且 31 条是 CONFOUNDED（无法判别）
全库 2410 条 multi spec：               **尚未跑**（按 ~4s/条估算约 2.7 小时）
  ⇒ 在跑完前不得再声称任何「全库通过率」
⚠️ S832 之后 A 类 4 条已转为 PASS，该子集真实数字需重跑才能更新（估 ~74%）
```

**④ 已排除的假设（下个会话不要重跑）**
```
❌ 「评估器窗口太短」—— `__l2SmoothCfg={on:false}`，平滑层未启用，smooth 不参与
❌ 「S829 是回归」—— S829 修的是传名不传索引，修完 v 从 0 变回正确值
❌ 「清空 actionStatePins 能证明因果」—— 清空后 `play()` 内部又写回 pins，A/B 结果相同
❌ 「state_sets 补 parameter 名」—— **用户明确否决**：游戏只执行它配置里写的东西，
   凭空补参数名 = 编造游戏没有的行为，违反「与游戏对齐」。此路永久封闭
```'''

OLD_96 = ('| **跨模型抽样真通过率** | **98.7%（147/149）**（2026-11-08，152 条抽样 / FAIL 0 '
          '/ CONFOUNDED 3 单列 / ERROR 2 已修至 2/2 PASS；分母只含 PASS+FAIL+ERROR） |')
NEW_96 = ('| **跨模型抽样真通过率**（⚠️ 仅 152 条抽样口径，**不是全库**） | '
          '**98.7%（147/149）**（2026-11-08，152 条抽样 / FAIL 0 / CONFOUNDED 3 单列 '
          '/ ERROR 2 已修至 2/2 PASS；分母只含 PASS+FAIL+ERROR）；'
          '**全库 2410 条 multi spec 尚未跑** ⇒ 本行不代表全库 |')

OLD_211 = '| 真通过率（阶段4 spec） | ✅ **98.7%**（147/149） | FAIL 0 |'
NEW_211 = ('| 真通过率（阶段4 spec，**抽样口径**） | ⚠️ **98.7%**（147/149，152 条抽样）'
           '**≠ 全库** | 全库 2410 条未跑 |')

NEW_TIME = ('**生成时间**：2026-11-09（本会话：change 通道 L4 三层修复 + 相对语义验收 4/4 '
            '；TROUBLESHOOTING §S830-S833）')


def main():
    raw = open(P, 'rb').read()
    crlf, lf_only = raw.count(SEP), raw.count(b'\n') - raw.count(SEP)
    print('读入 %d bytes  分隔符(\\r\\r\\n)=%d  其它LF=%d' % (len(raw), crlf, lf_only))
    lines = raw.split(SEP)
    n0 = len(lines)
    print('总行 %d' % n0)

    # ── 定位 2.10.5 区间：[start, end) ──
    start = end = None
    for i, ln in enumerate(lines):
        s = ln.decode('utf-8')
        if s.startswith('#### 2.10.5 `listener_data.change`'):
            start = i
        elif start is not None and s.startswith('#### 2.10.6'):
            end = i
            break
    if start is None or end is None:
        print('✗ 找不到 2.10.5 区间 start=%s end=%s' % (start, end))
        return 3
    print('2.10.5 区间: 第 %d-%d 行（共 %d 行）' % (start + 1, end, end - start))
    old_block = CRLF.join(lines[start:end]).decode('utf-8')
    print('  原首行: %s' % lines[start].decode('utf-8')[:60])
    print('  原末行: %s' % lines[end - 1].decode('utf-8')[:60])

    new_lines = NEW_2105.replace('\n', SEP.decode()).encode('utf-8').split(SEP)
    # 原文 2.10.5 后面跟着空行，新块自己以 ``` 结尾，保留一个空行分隔
    rebuilt = lines[:start] + new_lines + lines[end:]

    # ── 替换两处口径（按行号，不用全文 replace）──
    n_repl = 0
    for i, ln in enumerate(rebuilt):
        s = ln.decode('utf-8')
        if s == OLD_96:
            rebuilt[i] = NEW_96.encode('utf-8'); n_repl += 1
        elif s == OLD_211:
            rebuilt[i] = NEW_211.encode('utf-8'); n_repl += 1
        elif s.startswith('**生成时间**'):
            rebuilt[i] = NEW_TIME.encode('utf-8'); n_repl += 1
    print('按行号精确替换 %d 行（期望 3）' % n_repl)
    if n_repl != 3:
        print('✗ 替换数与预期不符，不写盘')
        return 3

    n1 = len(rebuilt)
    expect = n0 - (end - start) + len(new_lines)
    print('行数校验: %d - %d + %d = %d ; 实际 %d' % (n0, end - start, len(new_lines), expect, n1))
    if n1 != expect:
        print('✗ 行数自检不过，不写盘')
        return 3

    out = CRLF.join(rebuilt)
    open(P, 'wb').write(out)

    # ── 回读校验 ──
    chk = open(P, 'rb').read()
    sep2 = chk.count(SEP)
    t2 = chk.replace(SEP, b'\n').decode('utf-8')
    ok = (sep2 == n1 - 1 and t2.count('#### 2.10.5') == 1
          and '⚠️ 仅 152 条抽样口径' in t2 and 'state_modes' in t2)
    print('回读: %d bytes  分隔符=%d  总行=%d' % (len(chk), sep2, t2.count('\n') + 1))
    print('校验: %s' % ('✅ 通过' if ok else '✗ 失败'))
    return 0 if ok else 3


if __name__ == '__main__':
    sys.exit(main())

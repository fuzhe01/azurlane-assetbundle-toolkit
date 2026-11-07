#!/usr/bin/env python3
"""S499 修「初始化 Override 被曲线压住」：优先级 P_BASE(10) → P_STATE(30)。

## 现象（WF-16 第19步，连续两次偶发）
```
mingji_2 / ParamBox  期望=1（真源 start_value=1，range=[0,1]）  实测=**0**
initN=1  initModel='mingji_2'  ⇒ **初始化确实执行过**
curve_nature: 23 组全 **const**    state_sets: 不管它    costume 表: 无
```

## 根因
```
§461 用 `paramExec.put(pid, sv, P_BASE=10)` —— 最低优先级
而 const 曲线在**每帧**都会把该参数写回曲线的常值（对 ParamBox 就是 0）
⇒ P_BASE(10) 压不住曲线层 ⇒ 下一帧被抹回 0
⇒ 只有**某些时序**下才侥幸存活 ⇒ 这正是"偶发"的来源
```

## 为什么改成 P_STATE(30)
```
三分门的 const 分支本身就用 P_STATE：`paramExec.put(k, as[k], P_STATE)`（L9227）
⇒ 该层的语义就是「定值曲线时玩家状态优先」
⇒ 初始化 Override 本质也是「玩家状态」（真源初始值）
⇒ 用同一层 **既压得住曲线，又不会抢装扮（P_COSTUME=40）与 REL(26) 之上层**
⚠️ 不能更高：P_COSTUME(40) 是装扮 pin 层，初值不该压过用户显式装扮操作
```

## 同时补「值稳定」判据（审核给的两阈值）
```
CHANGE_EPS = 1e-3（判定"开始变化"）
REACH_TOL  = 0.05（判定"到达目标"）
⇒ 阶段1：等 |v-v0|>CHANGE_EPS
⇒ 阶段2：等 |v-target|<=REACH_TOL（**不是"等两次相同"**）
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

IDX = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(IDX)
    text = io.open(IDX, encoding='utf-8', newline='').read()
    if 'S499' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')

    # 找初始化块里的 paramExec.put(..., P_BASE)
    tgt = None
    for i, l in enumerate(lines):
        if 'paramExec.put(_pid, _sv, P_BASE)' in l:
            tgt = i
            break
    if tgt is None:
        print('FAIL: cannot find init put with P_BASE')
        return 1
    print('L%d: %s' % (tgt + 1, lines[tgt].strip()))

    old = '              paramExec.put(_pid, _sv, P_BASE);'
    new = ('              /* S499 P_BASE(10) 压不住 const 曲线 ⇒ 下一帧被抹回常值\n'
           '                 实证：mingji_2/ParamBox 真源 start_value=1，实测 0，initN=1\n'
           '                       曲线 23 组全 const，state_sets 不管它 ⇒ 只能是曲线压住\n'
           '                 改用 P_STATE(30)：与三分门 const 分支同层（L9227 用的就是 P_STATE）\n'
           '                 ⚠️ 不再更高：P_COSTUME(40) 是装扮 pin 层，初值不该压过用户显式操作 */\n'
           '              paramExec.put(_pid, _sv, P_STATE);')
    if lines[tgt].strip() == old.strip():
        lines[tgt] = new
        print('replaced with P_STATE')
    else:
        # 缩进不同就按内容替换
        lines[tgt] = lines[tgt].replace('P_BASE', 'P_STATE')
        print('fallback: replace P_BASE -> P_STATE on same line')

    out = nl.join(lines)
    if md5(IDX) != before:
        print('FAIL: changed before write')
        return 2
    io.open(IDX, 'w', encoding='utf-8', newline='').write(out)
    print('OK md5 %s -> %s' % (before, md5(IDX)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
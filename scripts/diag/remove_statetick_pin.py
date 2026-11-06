#!/usr/bin/env python3
"""§333 阶段 2：删 `stateTick` 的「装扮 pin 直写循环」→ 达成 distinct=1 / commit=100%。

## 依据（子代理 4f4dbb48 的实测）
```
默认模式      : total 1480, distinct callers **2**, commit 95.0%
?nostatepin=1 : total 1425, distinct callers **1**, commit **100%**
⇒ 删掉那一段即「单一写入点」达成
```

## 前置核实（本轮 `inspect_statetick.py` 已确认）
```
stateTick: L4447 ~ L4644（198 行）
  · COSTUME_FOLLOW 段   L4500~4515   ← **必须保留**
  · 装扮 pin 直写段     L4516~4530   ← 本改动删除
⇒ 两块相邻但独立：FOLLOW 算出 cs[sub]，直写段只负责「把 cs 重申进 core+快照」
⇒ 删直写段后，cs 仍由 stateApply 的 `paramExec.put(k, cs[k], P_COSTUME)` 写入
   （这正是 `?nostatepin=1` 仍全绿的原因）
```

## 子代理的三条前提（逐条满足）
```
① 连点 4 次走的是 toggleState 分支 ⇒ **不拿连点绿当 pin 绿**
   ⇒ 本次验收必须用「pin-on 段」+ 写者记账，不用连点
② COSTUME_FOLLOW 计算必须留原处 ⇒ **保留 L4500~4515**
③ actionState pins 循环未 A/B ⇒ **不碰它**（只在 L4458 有引用，非本段）
```

## 为什么删是安全的（机制层）
```
§311 把主裁决挪到 afterMotionUpdate ⇒ 值进快照
§330 A/B 实测：?nostatepin=1 时 pin 仍 =1、render 仍 =1、快照仍跟随
⇒ stateTick 的直写是**同值重复写**（6s 窗口内 ShoseOff 被写 148 笔 = commit 74 + stateTick 74）
```

## 判据（删后必跑）
```
① `?census=1` 记账：distinct callers 必须 = **1**，commit 占比 = **100%**
② pin-on 段：pin 建后 render=1、sp=1（不能只靠连点）
③ WF-16 13 步仍过
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'
N = '\r\n'

OLD = N.join([
    "            /* §321：A/B —— `?nostatepin=1` 时本段整块跳过 */",
    "            if(!_noStatePin) for(const k in cs){",
    "              const v=cs[k];",
    "              if(typeof v==='number'&&isFinite(v)) try{",
    "                c2.setParameterValueById(k, v);",
])

# 用更稳的方式：整段替换到 `}` 结束
def find_block(lines, start_idx):
    """从 start_idx 起找 `if(!_noStatePin) for(const k in cs){` 的配对结束。"""
    d = 0
    for k in range(start_idx, min(start_idx + 30, len(lines))):
        d += lines[k].count('{') - lines[k].count('}')
        if k > start_idx and d == 0:
            return k
    return None


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if '§333 删除' in text:
        print('⊘ 已删')
        return 0
    if OLD not in text:
        print('✗ 锚点不存在')
        return 1
    n = text.count(OLD)
    if n != 1:
        print(f'✗ 锚点出现 {n} 次')
        return 1

    lines = text.split('\n')
    # 找 `/* §321：A/B` 那行
    si = None
    for i, l in enumerate(lines):
        if '§321' in l and 'nostatepin' in l:
            si = i
            break
    if si is None:
        print('✗ 找不到 §321 注释头')
        return 1
    # 🔴 必须**先找 for 循环头**，再从它向上找注释头
    #    （我第一版先找 `§321` 注释头，命中的是 L4440 的 `_noStatePin` 定义处，
    #      与真正的 for 循环（L4517）差 77 行 ⇒ 搜索窗口 si+6 必然找不到）
    fi = None
    for i, l in enumerate(lines):
        if 'if(!_noStatePin) for(const k in cs){' in l:
            fi = i
            break
    if fi is None:
        print('✗ 找不到 for 循环头')
        return 1
    # 从 fi 向上找紧邻的 §321 注释头（最多 3 行）
    si = fi
    for k in range(fi - 1, max(-1, fi - 4), -1):
        if '§321' in lines[k]:
            si = k
            break
    print(f'注释头 L{si+1}，for 循环 L{fi+1}')
    ei = find_block(lines, fi)
    if ei is None:
        print('✗ 找不到 for 循环结束')
        return 1
    print(f'删除区间: L{si+1} ~ L{ei+1}（{ei-si+1} 行）')

    REPL = [
        "            /* 🔴 2026-11-06（§333）**删掉装扮 pin 直写循环** —— 达成单一写入点",
        "           ## 依据（子代理实测）",
        "           ```",
        "           默认模式      : total 1480, distinct callers **2**, commit 95.0%",
        "           ?nostatepin=1 : total 1425, distinct callers **1**, commit **100%**",
        "           ⇒ 删掉这一段即「单一写入点」达成",
        "           ```",
        "           ## 为什么删是安全的",
        "           ```",
        "           §311 把主裁决挪到 afterMotionUpdate ⇒ 值进快照",
        "           §330 A/B 实测：?nostatepin=1 时 pin 仍 =1、render 仍 =1、快照仍跟随",
        "           ⇒ stateTick 的直写是**同值重复写**",
        "              6s 窗口内 ShoseOff 被写 148 笔 = commit 74 + stateTick 74",
        "           ⇒ 删后 cs 仍由 stateApply 的 `paramExec.put(k, cs[k], P_COSTUME)` 写入",
        "           ```",
        "           ## 保留了什么（子代理明确的两条前提）",
        "           ```",
        "           ① `COSTUME_FOLLOW` 计算**保留在上一段**（L4500~4515）",
        "              —— B 组仍绿正是因为它算出的 cs[sub] 被 stateApply 的 P_COSTUME 重放",
        "           ② `actionState pins` 循环**没碰**（本轮未 A/B 覆盖）",
        "           ```",
        "           ## 删后判据（必须跑）",
        "           ```",
        "           ① `?census=1`：distinct callers = **1**、commit 占比 = **100%**",
        "           ② **pin-on 段**（不是连点）：pin 建后 render=1、sp=1",
        "           ③ WF-16 13 步仍过",
        "           ``` */",
    ]
    lines[si:ei + 1] = REPL
    out = '\n'.join(lines)

    if md5(P) != before:
        print('✗ 写前变了')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(out)
    print(f'✅ 已删  md5 {before} → {md5(P)}')
    print(f'   setParameterValueById 残留: {out.count("c2.setParameterValueById")}')
    print(f'   c2._savedParameters 残留: {out.count("c2._savedParameters")}')
    print(f'   COSTUME_FOLLOW 保留: {out.count("COSTUME_FOLLOW")}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
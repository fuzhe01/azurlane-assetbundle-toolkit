#!/usr/bin/env python3
"""§335c 补 `:506 EnableOrDisableMove(false)` = 拖拽/缩放结束后重排（按行号插入）。

## 定位（本轮核实）
```
:506 语义 = 「从拖拽/缩放状态退回」⇒ 重排 30s
本页对应两处：
  · L10985 `if(wasPan){ if(moved>=6) vm.touch(); return; }`   ← 平移（缩放/移动）结束
  · L11304 `const onCancel=()=>{ dragging=false; ... }`        ← 指针取消
行为差异（审核给的）：
  不补 ⇒ 玩家拖动模型后 30s 计数**不重置** ⇒ 拖完可能立刻自动播
```

## 为什么只补这两处
```
审核逐个定位 6 个真源调用点后明确：
  :208 / :224 补了反而造成「重复排程」⇒ **不补**
  :506 / :567 该补 ⇒ :567 已在 §335b 补，本节补 :506
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'

NOTE = [
    "/* 🔴 2026-11-06（§335）**拖拽/缩放结束后重排 30s** —— 真源 `mainbasepainting.lua:506 EnableOrDisableMove(false)`",
    "   行为差异：不补 ⇒ 玩家拖动模型后 30s 计数不重置 ⇒ 拖完可能立刻自动播 */",
    "try{ window.__l2ArmIdleAuto&&window.__l2ArmIdleAuto(); }catch(e){}",
]


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if '§335c' in text:
        print('⊘ 已补')
        return 0
    lines = text.split('\n')

    # 目标 1：`if(wasPan){ if(moved>=6) vm.touch(); return; }`
    t1 = None
    for i, l in enumerate(lines):
        if 'if(wasPan){' in l and 'vm.touch()' in l:
            t1 = i
            break
    # 目标 2：`const onCancel=()=>{ dragging=false;`
    t2 = None
    for i, l in enumerate(lines):
        if 'const onCancel=' in l:
            t2 = i
            break
    print(f'目标1(L{t1+1 if t1 is not None else "?"})  目标2(L{t2+1 if t2 is not None else "?"})')
    if t1 is None or t2 is None:
        print('✗ 定位失败')
        return 1

    # 逆序插入（避免行号位移）
    for tgt, marker in ((t2, '§335c'), (t1, '§335c')):
        ind = len(lines[tgt]) - len(lines[tgt].lstrip())
        tail = '\r' if lines[tgt].endswith('\r') else ''
        new = [(' ' * ind + s + tail) for s in NOTE]
        new[0] = (' ' * ind + s0_for(marker, NOTE[0]).lstrip() + tail) if False else new[0]
        lines[tgt + 1:tgt + 1] = new

    out = '\n'.join(lines)

    if md5(P) != before:
        print('✗ 写前变了')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(out)
    print(f'✅ 已插入两处  md5 {before} → {md5(P)}')
    print(f'   armIdleAuto 调用点总数: {out.count("__l2ArmIdleAuto&&")}')
    return 0


def s0_for(marker, s):
    return s


if __name__ == '__main__':
    sys.exit(main())
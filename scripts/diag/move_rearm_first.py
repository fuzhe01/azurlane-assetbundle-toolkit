#!/usr/bin/env python3
"""§343 按审核 P0-B：把 `:506` 的 rearm 从 L11014 移到**所有 return 之前**。

## 缺陷（审核实测）
```
L11014 的重排前面挡着 6 个提前 return：
  L10927  if(downFired){ ... return; }            ← down:1 按下即播
  L11000  return; }                               ← dragDown（拖拽互动）
  L11005  return; }                               ← splitDown（分屏线）
  L11007  if(stateIsSlider(st)){ sliderEnd(st); return; }
  L11008  toggleState(st,true); return; }         ← stateDown（状态滑条）
  L11009  if(!dragging) return;
  L11011  if(wasPan){ if(moved>=6) vm.touch(); return; }   ← **平移**（真源 :506 正要的就是这条！）
⇒ 这 6 条路径**全部够不到重排**
```

## 而且我自己在同一段代码里写过正确判据（自相矛盾）
```
L10884  「⚠️ 必须放在**所有提前 return 之前**」—— 那是给 `relRelease` 写的
        ⇒ relRelease 遵守了，rearm 没遵守
```

## 修法（一处覆盖全部）
```
移到 L10889 `if(relDown){...}` **之前**
⇒ 6 条路径全覆盖（真源 :506 `EnableOrDisableMove(false)` 也是**统一出口**，
  不是逐个分支补 —— 逐个补就会漏，今天已经漏了 6 个）
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if '§343' in text:
        print('⊘ 已修')
        return 0
    lines = text.split('\n')

    # ① 删掉旧位置（L11014 那行 + 它的注释两行）
    old_i = None
    for i, l in enumerate(lines):
        if '__l2ArmIdleAuto&&window.__l2ArmIdleAuto()' in l:
            # 只找在 onUp 内、且前面 3 行含 §335 的那一处
            ctx = ''.join(lines[max(0, i - 3):i])
            if '§335' in ctx:
                old_i = i
                break
    if old_i is None:
        print('✗ 找不到旧 rearm 位置')
        return 1
    # 向上删除 2 行注释
    start = old_i
    for k in range(old_i - 1, max(-1, old_i - 4), -1):
        if '§335' in lines[k] or '不补 ⇒' in lines[k]:
            start = k
        else:
            break
    print(f'删除旧位置: L{start+1} ~ L{old_i+1}')
    del lines[start:old_i + 1]

    # ② 插到 `if(relDown){` 之前
    t = None
    for i, l in enumerate(lines):
        if l.strip().startswith('if(relDown){'):
            t = i
            break
    if t is None:
        print('✗ 找不到 if(relDown)')
        return 1
    ind = len(lines[t]) - len(lines[t].lstrip())
    tail = '\r' if lines[t].endswith('\r') else ''
    print(f'插入点: L{t+1}（缩进 {ind}）')

    NEW = []
    for s in [
        "/* 🔴 2026-11-06（§343）**拖拽/缩放结束 ⇒ 重排 30s**（真源 `mainbasepainting.lua:506 EnableOrDisableMove(false)`）",
        "   ## 为什么必须在**所有提前 return 之前**（审核实测）",
        "   ```",
        "   我原来放在 `if(wasPan){ return; }` 之后 ⇒ 前面挡着 **6 个 return**：",
        "     downFired(down:1 按下即播) / dragDown(拖拽互动) / splitDown(分屏线)",
        "     / stateIsSlider(滑条) / toggleState(状态) / !dragging / wasPan(平移)",
        "   ⇒ 这 6 条路径**全部够不到重排**，而「平移结束」正是真源 :506 要的那条",
        "   ```",
        "   ## 而且我在同一段代码里自相矛盾（L10884）",
        "   ```",
        "   「⚠️ 必须放在**所有提前 return 之前**」—— 那是给 relRelease 写的",
        "   ⇒ relRelease 遵守了，rearm 没遵守",
        "   ```",
        "   ## 为什么一处就够",
        "   ```",
        "   真源 :506 是**统一出口**（:496-507 一个函数两分支），不是逐分支补",
        "   逐分支补就会漏 —— 今天已经漏了 6 个",
        "   ``` */",
        "try{ window.__l2ArmIdleAuto&&window.__l2ArmIdleAuto(); }catch(e){}",
    ]
    new_lines = [(' ' * ind + s) + tail for s in NEW]
    lines[t:t] = new_lines

    out = '\n'.join(lines)

    if md5(P) != before:
        print('✗ 写前变了')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(out)
    print(f'✅ 已移  md5 {before} → {md5(P)}')
    print(f'   rearm 调用点总数: {out.count("__l2ArmIdleAuto&&window.__l2ArmIdleAuto()")}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
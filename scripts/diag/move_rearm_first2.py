#!/usr/bin/env python3
"""§343b 把 `:506` 的 rearm 移到所有 return 之前（简化版，不用大段注释）。

缺陷（审核实测，我核过）：
  rearm 前挡着 6 个提前 return：
    L10927 downFired / L11000 dragDown / L11005 splitDown /
    L11007 slider / L11008 toggleState / L11009 !dragging / L11011 wasPan
  ⇒ 6 条路径够不到；而「平移结束」正是真源 :506 要的那条

我在同一段代码里自相矛盾（L10884 给 relRelease 写过「必须在所有提前 return 之前」）
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'

NOTE = [
    "/* §343 拖拽/缩放结束 ==> 重排 30s（真源 mainbasepainting.lua:506 EnableOrDisableMove(false)）",
    "   必须在**所有提前 return 之前** —— 原位置之前挡着 6 个 return：",
    "   downFired / dragDown / splitDown / slider / toggleState / !dragging / wasPan",
    "   （L10884 给 relRelease 写过同样判据，我这次漏了） */",
    "try{ window.__l2ArmIdleAuto&&window.__l2ArmIdleAuto(); }catch(e){}",
]


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if '§343' in text:
        print('⊘ 已修')
        return 0
    lines = text.split('\n')

    # ① 找旧位置（onUp 内、前面有 §335 注释的那处）
    old_i = None
    for i, l in enumerate(lines):
        if '__l2ArmIdleAuto&&window.__l2ArmIdleAuto()' in l and '§335' in ''.join(lines[max(0, i - 3):i]):
            old_i = i
            break
    if old_i is None:
        print('✗ 找不到旧 rearm')
        return 1
    start = old_i
    for k in range(old_i - 1, max(-1, old_i - 4), -1):
        s = lines[k].strip()
        if s.startswith('/*') or '不补' in s or '行为差异' in s:
            start = k
        else:
            break
    print(f'删除旧位置 L{start+1}~L{old_i+1}')
    del lines[start:old_i + 1]

    # ② 插到 if(relDown){ 之前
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
    print(f'插入点 L{t+1} 缩进 {ind}')
    lines[t:t] = [(' ' * ind + s) + tail for s in NOTE]

    out = '\n'.join(lines)
    if md5(P) != before:
        print('✗ 写前变了')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(out)
    print(f'✅ 已移  md5 {before} -> {md5(P)}')
    print(f'   rearm 调用点: {out.count("__l2ArmIdleAuto&&window.__l2ArmIdleAuto()")}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
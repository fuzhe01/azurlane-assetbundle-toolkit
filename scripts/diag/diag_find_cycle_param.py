"""定位「换台」的真实载体：扫 idle1 全部曲线的参数，找 3 态循环。

## 为什么换方法
`touch_drag27` 已排除（0..11 实测 12 档全不同，无循环）。
不再猜参数，改为**数据驱动**：
  ① 读 idle1.motion3.json 的全部曲线，列出每个参数的分段值
  ② 筛出「多段跳变」或「首末不同」的参数（这些才可能承载画面切换）
  ③ 对候选逐个扫值域，用 ArtMesh bbox 判断是否有 3 态

## 判据
曲线里某参数有 >=3 个不同取值 ⇒ 它有 3 档以上形态 ⇒ 换台候选。
"""
import json
import os
import sys

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

ROOT = _ROOT
MODEL = 'feiteliekaer_4'
MOTION = os.path.join(ROOT, 'Output', 'Live2D', MODEL, 'motion', 'idle1.motion3.json')


def decode_segments(segs):
    """把 Cubism 曲线 Segments 解成 [(t, v)] 关键点。

    Segments 格式：[type, t0, v0, (type, ...)*]
      type 0 = Linear:   后面跟 t1, v1
      type 1 = Bezier:   后面跟 c1t,c1v,c2t,c2v,t1,v1
      type 2 = Stepped:  后面跟 t1, v1
      type 3 = InverseStepped: 后面跟 t1, v1
    """
    if not segs or len(segs) < 3:
        return []
    pts = [(segs[1], segs[2])]
    i = 3
    while i < len(segs):
        t = segs[i]
        if t == 0:      # Linear
            if i + 2 >= len(segs):
                break
            pts.append((segs[i + 1], segs[i + 2]))
            i += 3
        elif t == 1:    # Bezier
            if i + 6 >= len(segs):
                break
            pts.append((segs[i + 5], segs[i + 6]))
            i += 7
        elif t in (2, 3):   # Stepped / InverseStepped
            if i + 2 >= len(segs):
                break
            pts.append((segs[i + 1], segs[i + 2]))
            i += 3
        else:
            break
    return pts


def main():
    print('== 扫 idle1 全部曲线，找「多档位」参数（换台候选）==')
    if not os.path.isfile(MOTION):
        print('找不到 %s' % MOTION)
        return
    j = json.load(open(MOTION, encoding='utf-8'))
    curves = j.get('Curves') or []
    print('  idle1 曲线数: %d' % len(curves))
    print()

    multi = []
    consts = 0
    for c in curves:
        pid = c.get('Id') or ''
        if c.get('Target') != 'Parameter':
            continue
        pts = decode_segments(c.get('Segments'))
        if not pts:
            continue
        vals = sorted(set(round(v, 3) for _, v in pts))
        if len(vals) == 1:
            consts += 1
            continue
        if len(vals) >= 3:
            multi.append((pid, len(vals), vals, pts[0], pts[-1]))

    print('  常量曲线: %d' % consts)
    print('  多值曲线: %d（其中 >=3 个不同值: %d）' % (len(curves) - consts, len(multi)))
    print()
    print('  === >=3 个不同取值的参数（换台候选）===')
    for pid, nv, vals, first, last in sorted(multi, key=lambda x: -x[1]):
        print('    %-22s %2d 档  %s' % (pid, nv, vals[:10]))
        print('        首(t=%.2f,v=%.2f) 末(t=%.2f,v=%.2f)' % (first[0], first[1], last[0], last[1]))

    print()
    print('  === 首末值不同的参数（idle 自己会保持/变化）===')
    diff_end = []
    for c in curves:
        pid = c.get('Id') or ''
        if c.get('Target') != 'Parameter':
            continue
        pts = decode_segments(c.get('Segments'))
        if len(pts) < 2:
            continue
        if abs(pts[0][1] - pts[-1][1]) > 1e-6:
            diff_end.append((pid, pts[0][1], pts[-1][1]))
    for pid, a, b in diff_end[:25]:
        print('    %-22s %.3f -> %.3f' % (pid, a, b))
    if not diff_end:
        print('    (无)')


if __name__ == '__main__':
    main()

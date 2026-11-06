#!/usr/bin/env python3
"""直接比两张截图的**左右脚区域**，判「两只脚是否都变」。

## 为什么不用 shot_budget --crop
```
它的输出文件名固定为 `<name>.crop.png` ⇒ 多次调用互相覆盖（实测四个文件只剩一个）
⇒ 改为自己用 PIL 裁 + 统计，不依赖中间文件
```
## 判据
```
左脚区 (661,594) 半径 70 · 右脚区 (1011,656) 半径 70
对这两块，分别算 shoe0 与 shoe1 的**平均色差**：
  两块都 > 阈值 ⇒ 两只脚都变了
  只有左脚变    ⇒ 真的只有一只
```
"""
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

D = r'D:\azurlane-assetbundle-toolkit\.diag\shots2'
LF = (661, 594)
RF = (1011, 656)
HALF = 70

try:
    from PIL import Image
except Exception as e:
    print(f'✗ 需要 Pillow: {e}')
    sys.exit(1)


def region_stats(path, cx, cy, half=HALF):
    im = Image.open(path).convert('RGB')
    w, h = im.size
    x0, y0 = max(0, cx - half), max(0, cy - half)
    x1, y1 = min(w, cx + half), min(h, cy + half)
    box = im.crop((x0, y0, x1, y1))
    px = list(box.getdata())
    n = len(px)
    if not n:
        return None
    avg = tuple(sum(p[i] for p in px) / n for i in range(3))
    # 深色像素占比（鞋是黑/深褐，裸足是肤色）
    dark = sum(1 for p in px if (p[0] + p[1] + p[2]) / 3 < 90) / n
    return {'n': n, 'avg': tuple(round(v, 1) for v in avg), 'dark': round(dark, 4),
            'box': (x0, y0, x1, y1), 'size': box.size}


def diff_stats(p0, p1, cx, cy, half=HALF):
    a = Image.open(p0).convert('RGB')
    b = Image.open(p1).convert('RGB')
    w, h = a.size
    x0, y0 = max(0, cx - half), max(0, cy - half)
    x1, y1 = min(w, cx + half), min(h, cy + half)
    A = list(a.crop((x0, y0, x1, y1)).getdata())
    B = list(b.crop((x0, y0, x1, y1)).getdata())
    n = min(len(A), len(B))
    if n == 0:
        return None
    tot = 0.0
    changed = 0
    for i in range(n):
        d = sum(abs(A[i][k] - B[i][k]) for k in range(3)) / 3
        tot += d
        if d > 12:
            changed += 1
    return {'meanDelta': round(tot / n, 2), 'changedPct': round(changed / n * 100, 2),
            'n': n}


def main():
    p0 = os.path.join(D, 'shoe0.png')
    p1 = os.path.join(D, 'shoe1.png')
    for p in (p0, p1):
        if not os.path.isfile(p):
            print(f'✗ 缺 {p}')
            return 1

    print('=' * 92)
    print('左右脚区域对比（ShoseOff 0 → 1）')
    print('=' * 92)

    for tag, pt in (('左脚', LF), ('右脚', RF)):
        s0 = region_stats(p0, pt[0], pt[1])
        s1 = region_stats(p1, pt[0], pt[1])
        d = diff_stats(p0, p1, pt[0], pt[1])
        print(f'\n【{tag} ({pt[0]},{pt[1]})】')
        if s0:
            print(f'  shoe0: 均色={s0["avg"]}  深色占比={s0["dark"]*100:.1f}%  '
                  f'盒={s0["box"]} {s0["size"]}')
        if s1:
            print(f'  shoe1: 均色={s1["avg"]}  深色占比={s1["dark"]*100:.1f}%')
        if s0 and s1:
            dd = sum(abs(s0['avg'][k] - s1['avg'][k]) for k in range(3)) / 3
            print(f'  ⇒ 均色差 = {dd:.1f}/255')
            print(f'  ⇒ 深色占比变化 = {abs(s1["dark"]-s0["dark"])*100:.1f} 个百分点')
        if d:
            print(f'  ⇒ 逐像素：平均色差 {d["meanDelta"]}/255，'
                  f'变化(d>12) 占 {d["changedPct"]}%')

    print('\n' + '=' * 92)
    print('【判读】')
    print('=' * 92)
    print('''  · 深色占比明显下降（鞋→裸足）且逐像素变化 >5% ⇒ 该脚**变了**
  · 若左脚变、右脚不变 ⇒ 只有一只鞋受控（模型侧确认）
  · 若两脚都变 ⇒ 用户对，缺的东西不在这个 mocs 的 ShoseOff 上''')
    return 0


if __name__ == '__main__':
    sys.exit(main())

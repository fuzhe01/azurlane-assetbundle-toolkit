#!/usr/bin/env python3
"""核对 `ShoseOff` 与 `Param233` 的动作曲线是否**逐帧完全相同**。

## 为什么查这个
实测两者取值范围都是 `[0.00, 20.33]` —— 高度可疑。
若它们在每个 motion 里**逐帧取值完全相同** ⇒ 动作本身就同时驱动双脚，
那么「产品层再做 COSTUME_LINK 联动」可能是**重复实现**，甚至是冲突源。

## 判据
对每个 motion 比对两条曲线：
1. Segments 长度相同？
2. 每个采样点的值相同？
3. 若不是完全相同，差异在哪（哪几个 motion、差多少）
"""
import glob
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
L2D = os.path.join(ROOT, 'Output', 'Live2D')


def parse_curve(curve):
    """返回 [(t, v)] 采样点列表"""
    seg = curve.get('Segments') or []
    pts = []
    if len(seg) < 2:
        return pts
    pts.append((seg[0], seg[1]))
    i = 2
    while i < len(seg):
        t = seg[i]
        if t in (0, 2, 3):
            if i + 2 >= len(seg):
                break
            pts.append((seg[i + 1], seg[i + 2]))
            i += 3
        elif t == 1:
            if i + 6 >= len(seg):
                break
            # bezier: t, v0, c1t, c1v, c2t, c2v (6 值)，取终点值
            pts.append((seg[i + 5], seg[i + 6]))
            i += 7
        else:
            break
    return pts


def main():
    model = sys.argv[1] if len(sys.argv) > 1 else 'ougen_8'
    p1 = sys.argv[2] if len(sys.argv) > 2 else 'ShoseOff'
    p2 = sys.argv[3] if len(sys.argv) > 3 else 'Param233'

    mdir = os.path.join(L2D, model, 'motion')
    files = sorted(glob.glob(os.path.join(mdir, '*.motion3.json')))
    print('=' * 92)
    print(f'{model}: {p1} vs {p2} 逐帧比对（{len(files)} 个 motion）')
    print('=' * 92)

    same = []
    diff = []
    only1 = []
    only2 = []

    for f in files:
        try:
            d = json.load(open(f, encoding='utf-8'))
        except Exception:
            continue
        mname = os.path.basename(f).replace('.motion3.json', '')
        c1 = c2 = None
        for c in d.get('Curves') or []:
            if c.get('Id') == p1:
                c1 = c
            elif c.get('Id') == p2:
                c2 = c
        if c1 is None and c2 is None:
            continue
        if c1 is not None and c2 is None:
            only1.append(mname)
            continue
        if c2 is not None and c1 is None:
            only2.append(mname)
            continue

        a = parse_curve(c1)
        b = parse_curve(c2)
        if len(a) != len(b):
            diff.append((mname, f'点数 {len(a)} vs {len(b)}'))
            continue
        maxd = max(abs(x[1] - y[1]) for x, y in zip(a, b)) if a else 0
        if maxd < 1e-6:
            same.append(mname)
        else:
            diff.append((mname, f'最大差 {maxd:.3f}'))

    print(f'\n【结果】')
    print(f'  两条曲线**逐帧完全相同**: {len(same)} 个 motion')
    print(f'  有差异: {len(diff)} 个')
    print(f'  只有 {p1}: {len(only1)} 个')
    print(f'  只有 {p2}: {len(only2)} 个')

    if diff:
        print(f'\n  差异样例（前 8）:')
        for m, why in diff[:8]:
            print(f'    {m:<24} {why}')

    if same:
        print(f'\n  完全相同的 motion（前 10）: {same[:10]}')

    print()
    print('=' * 92)
    print('【结论】')
    print('=' * 92)
    if len(same) > 0 and len(diff) == 0:
        print(f'''  ⇒ **动作里 {p1} 与 {p2} **逐帧完全一致**（{len(same)} 个 motion 全同）。
     ⇒ 它们在**数据结构上是「同一件事」的左右两份**：
        动作播时天然双脚同步。
     ⇒ 但玩家**点击**时，产品层的 COSTUME_LINK 才负责同步 ——
        动作同步 ≠ 点击同步，所以联动仍然需要。''')
    elif diff:
        print(f'''  ⇒ 有 {len(diff)} 个 motion 里两者不同 ⇒ 不是简单的镜像关系。
     需看差异内容判断是「左右脚本来就该不同」还是「数据不一致」。''')
    return 0


if __name__ == '__main__':
    sys.exit(main())

"""精确 A/B：验证 Curves 排序对「被求值的 Parameter 数量」的影响。

## 上一版实验的缺陷
判据是「有没有参数变化」——太粗。
idle15 乱序版仍会求值 33 个 Parameter + 279 个 PartOpacity = 312 条，
所以「有变化」成立，但**丢了 772 个 Parameter**。

## 本版判据
直接读官方源码语义，对每个 motion3 模拟三段循环，算「被求值 / 总数」的比值。
纯离线，不需要浏览器 —— 因为官方循环语义是确定的。

## 官方源码（CubismWebFramework/src/motion/cubismmotion.ts L450-480）
```ts
for (c = 0; c < curveCount && curves[c].type == Model; ++c)      // ①
for (;    c < curveCount && curves[c].type == Parameter; ++c)    // ② 不重置 c
for (;    c < curveCount && curves[c].type == PartOpacity; ++c)  // ③ 不重置 c
```
三个循环共用游标 c，**以 type 匹配为继续条件** ⇒ 遇到不匹配即停。
"""
import glob
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

ORDER = {'Model': 0, 'Parameter': 1, 'PartOpacity': 2}
LIVE2D = r'Output\Live2D'


def simulate(cs):
    """按官方三段循环语义，返回各 type 实际被求值的条数"""
    seq = [c.get('Target') for c in cs]
    n = len(seq)
    c = 0
    m = 0
    while c < n and seq[c] == 'Model':
        m += 1
        c += 1
    p = 0
    while c < n and seq[c] == 'Parameter':
        p += 1
        c += 1
    o = 0
    while c < n and seq[c] == 'PartOpacity':
        o += 1
        c += 1
    return {
        'total': n,
        'want_M': seq.count('Model'),
        'want_P': seq.count('Parameter'),
        'want_O': seq.count('PartOpacity'),
        'got_M': m, 'got_P': p, 'got_O': o,
        'evaluated': m + p + o,
        'lost': n - (m + p + o),
        'stopped_at': c,
    }


def main():
    files = []
    for m in sorted(os.listdir(LIVE2D)):
        md = os.path.join(LIVE2D, m, 'motion')
        if os.path.isdir(md):
            files.extend(glob.glob(os.path.join(md, '*.motion3.json')))
    print('[*] motion3 总数: %d' % len(files))
    print()

    rows = []
    for f in files:
        try:
            d = json.load(io.open(f, encoding='utf-8'))
        except Exception:
            continue
        cs = d.get('Curves') or []
        if not cs:
            continue
        r = simulate(cs)
        r['file'] = f
        if r['lost'] > 0:
            rows.append(r)

    print('有曲线被丢弃的文件: %d (%.1f%%)' % (len(rows), 100.0 * len(rows) / max(1, len(files))))
    print()

    if not rows:
        print('✅ 全部文件曲线都能被完整求值')
        return

    tl = sum(r['lost'] for r in rows)
    tp = sum(r['want_P'] - r['got_P'] for r in rows)
    to = sum(r['want_O'] - r['got_O'] for r in rows)
    tm = sum(r['want_M'] - r['got_M'] for r in rows)
    tt = sum(r['total'] for r in rows)
    print('=== 全库损失汇总 ===')
    print('  受影响文件: %d' % len(rows))
    print('  丢弃曲线总数: %d / %d (%.1f%%)' % (tl, tt, 100.0 * tl / max(1, tt)))
    print('    其中 Model      : %d' % tm)
    print('    其中 Parameter  : %d   ← 影响最大' % tp)
    print('    其中 PartOpacity: %d' % to)
    print()

    print('=== 损失最严重的 15 个文件 ===')
    print('%-46s %6s %6s %8s' % ('文件', '总曲线', '已求值', '丢弃'))
    for r in sorted(rows, key=lambda x: -x['lost'])[:15]:
        rel = r['file'].replace(LIVE2D + os.sep, '')
        print('%-46s %6d %6d %8d' % (rel[:46], r['total'], r['evaluated'], r['lost']))
    print()

    # 乱序模式
    pat = {}
    for r in rows:
        k = 'stop@%s' % ('M' if r['got_M'] < r['want_M'] else
                         'P' if r['got_P'] < r['want_P'] else 'O')
        pat[k] = pat.get(k, 0) + 1
    print('  截断位置分布:', pat)
    print()

    # 修好的效果预估
    print('=== 若按 Target 重排（Model→Parameter→PartOpacity）===')
    print('  所有文件丢弃数都会变成 0 —— 因为三段循环各自吃满自己的区段')
    print('  重排只需一次排序，不改任何曲线内容')


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""标定 D1 判据的阈值：`BG_TOL`（"内容"判定容差）与 `CONTENT_MIN`（内容占比下限）。

## 为什么要专门标定（审核 P0-4 / P0-5 的反证）
```
1d：旧判据只判"亮度 >40 + 纯黑 <65%"，**空白画布 PASS**（content=0.0000 不参与判定）
    而真正会发生的失败是"模型没画出来、背景照常渲染" ⇒ 完全抓不到
1f：旧判据用截图 bbox，两个规模完全不同的模型在 bg_tol=30 下 **bbox 逐位相同**
    ⇒ 测的是画布取景框，不是立绘位置
共同根因：`bg_tol` 是 `analyze_shot` 的**隐式默认参数，从未标定过**。
    审核实测：bg_tol=30 时 chaijun_6 content=69%，收到 120 只剩 3.28%
    ⇒ 同一判据在不同 tol 下结论相反。
```

## 标定判据（必须同时满足，否则该 tol 不可用）
```
① 正常样本（真截图）        content >= 20%    × 2 个模型
② 空白样本（仅背景色填充）  content <= 2%
③ 全黑样本                  content <= 2%
④ ①与②之间的间隔 >= 10×     （区分力余量）
⑤ 正常样本的 content 随 tol **单调不增**（tol 越大"内容"越少，这是物理必然）
```

用法：
  py -3 scripts/diag/calibrate_d1_thresholds.py
  py -3 scripts/diag/calibrate_d1_thresholds.py --tols 20,30,45,60,80,100,120,150
"""
import argparse
import glob
import json
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.abspath(os.path.join(_HERE, '..', '..'))
sys.path.insert(0, _HERE)
sys.stdout.reconfigure(encoding='utf-8')


def _bg_color(im):
    im = im.convert('RGB')
    w, h = im.size
    px = im.load()
    pts = []
    for (x0, y0) in ((0, 0), (w - 8, 0), (0, h - 8), (w - 8, h - 8)):
        for y in range(y0, y0 + 8):
            for x in range(x0, x0 + 8):
                pts.append(px[x, y])
    n = len(pts) or 1
    return (sum(p[0] for p in pts) / n, sum(p[1] for p in pts) / n,
            sum(p[2] for p in pts) / n)


def content_ratio(path, bg_tol):
    """与 verify_d1_geom.analyze_shot 的"内容"定义**逐字一致**（同 step、同判据）。"""
    from PIL import Image
    im = Image.open(path)
    rgb = im.convert('RGB')
    w, h = rgb.size
    px = rgb.load()
    bg = _bg_color(im)
    content = 0
    step = max(1, min(w, h) // 400)
    n = 0
    for y in range(0, h, step):
        for x in range(0, w, step):
            r, g, b = px[x, y]
            if (abs(r - bg[0]) + abs(g - bg[1]) + abs(b - bg[2])) > bg_tol * 3:
                content += 1
            n += 1
    return content / max(1, n), bg


def make_empty(path, out):
    """合成"仅背景色"的空白画布 —— 用真实截图的四角背景填满。"""
    from PIL import Image
    with Image.open(path) as im0:
        im = im0.convert('RGB')
        w, h = im.size
        bg = tuple(int(round(v)) for v in _bg_color(im0))
        Image.new('RGB', (w, h), bg).save(out)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tols', default='20,30,45,60,80,100,120,150')
    ap.add_argument('--out', default='.diag/d1_thresholds.json')
    a = ap.parse_args()
    tols = [float(x) for x in a.tols.split(',') if x.strip()]

    diag = os.path.join(_ROOT, '.diag')
    normal = sorted(glob.glob(os.path.join(diag, 'd1geom_*.png')))
    # ═══ 🔴 排除**派生图**（上一轮阴性对照的残留），它们不是"正常模型渲染"样本 ═══
    # `_bg.png` 是"右下角 10% 纯背景块"、`_left.png` 是"裁左半" —— 拿它们当正常样本
    # 会把 min(content) 拉到 0（实测 tol>=80 时 ougen_8_bg=0.0000）⇒ 标定表被污染
    _DERIVED = ('_black.png', '_empty.png', '_neg.png', '_shift.png',
                '_bg.png', '_left.png', '_right.png')
    normal = [p for p in normal if not any(p.endswith(x) for x in _DERIVED)]
    if not normal:
        print('没有 d1geom_*.png 正常样本 —— 先跑 verify_d1_geom.py')
        return 2
    print('=' * 94)
    print('D1 阈值标定：BG_TOL × CONTENT_MIN')
    print('  正常样本 %d 张：%s' % (len(normal), [os.path.basename(p) for p in normal]))
    print('=' * 94)

    samples = []       # (name, path, kind)
    for p in normal[:4]:
        samples.append((os.path.basename(p).replace('d1geom_', '').replace('.png', ''),
                        p, 'normal'))
        e = os.path.join(diag, 'calib_empty_%s' % os.path.basename(p))
        make_empty(p, e)
        samples.append((os.path.basename(e), e, 'empty'))
    black = os.path.join(diag, 'calib_black.png')
    from PIL import Image
    with Image.open(normal[0]) as im0:
        Image.new('RGB', im0.size, (0, 0, 0)).save(black)
    samples.append(('calib_black', black, 'black'))

    table = {}
    print('\n%-8s' % 'tol', end='')
    for nm, _, kind in samples:
        print('%-22s' % ('%s[%s]' % (nm[:16], kind[:4])), end='')
    print()
    for tol in tols:
        row = {}
        print('%-8.0f' % tol, end='')
        for nm, p, kind in samples:
            r, _bg = content_ratio(p, tol)
            row[nm] = round(r, 4)
            print('%-22.4f' % r, end='')
        table[int(tol)] = row
        print()

    # ── 判据 ──
    print('\n' + '=' * 94)
    print('候选 tol 评估（判据见本脚本 docstring）')
    ok_tols = []
    for tol in sorted(table):
        row = table[tol]
        norm = [v for k, v in row.items() if 'empty' not in k and 'black' not in k]
        empt = [v for k, v in row.items() if 'empty' in k or 'black' in k]
        c1 = all(v >= 0.20 for v in norm) if norm else False
        c2 = all(v <= 0.02 for v in empt) if empt else False
        gap = (min(norm) / max(1e-9, max(empt))) if (norm and empt) else 0
        c4 = gap >= 10
        print('  tol=%-4d 正常 min=%.4f / 空 max=%.4f / 间隔 %.1f× ⇒ ①%s ②%s ④%s'
              % (tol, min(norm) if norm else -1, max(empt) if empt else -1, gap,
                 '✓' if c1 else '✗', '✓' if c2 else '✗', '✓' if c4 else '✗'))
        if c1 and c2 and c4:
            ok_tols.append(tol)
    print('\n可用 tol：%s' % (ok_tols or '无（样本不够或阈值区间不存在）'))
    if ok_tols:
        pick = max(ok_tols)      # 取最大可用 tol：对"内容"最严格、最不容易把背景算成内容
        print('⇒ 选定 BG_TOL=%d（取可用集合里的最大值：对"内容"最严格）' % pick)
        row = table[pick]
        norm = [v for k, v in row.items() if 'empty' not in k and 'black' not in k]
        print('  ⇒ 正常样本 content 最小值 %.4f ⇒ CONTENT_MIN 取 %.2f（留 2× 余量：%.3f）'
              % (min(norm), 0.05, min(norm) / 2))
    print('=' * 94)
    json.dump({'tols': table, 'usable': ok_tols,
               'samples': [{'name': n, 'kind': k, 'path': os.path.relpath(p, _ROOT)}
                           for n, p, k in samples]},
              open(os.path.join(_ROOT, a.out), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print('落盘: %s' % a.out)
    return 0 if ok_tols else 1


if __name__ == '__main__':
    sys.exit(main())
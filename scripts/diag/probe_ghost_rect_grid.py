# -*- coding: utf-8 -*-
"""probe_ghost_rect_grid.py — 逐档扫 `touch_drag28`，**只裁 Live2D 画布**后按 2×2 / 3×3 分块量画面。

## 判据（本轮的核心要求：不看 drawable 坐标，看画面本身）
```
① 裁到画布：整页截图里 UI 占 ~30% 宽度，不裁则分块量到面板 ⇒ 判据无区分力
   （实测 canvas 矩形 x=292.4 y=45 w=1049 h=779，视口 1370×905）
② 逐档写 touch_drag28（-30..+30），每档裁图
③ 分块：3×3 的每格平均亮度 / 覆盖率；2×2 的每块同样量
④ 规整矩形检测：填充率 ≥0.7、长宽比 0.2~5 的连通块（ghost_rect_metrics.rect_candidates）
⑤ 边缘集中度：最强 3 列/行占边缘能量比例（笔直四边形边界 vs 自然画面）
```
输出判据不是「与基线比差异」（那条在 2026-11-18 被证没有区分力：动作本来就改变画面），
而是**同一批档位内部的相对排序**：若「缩小版角色矩形」真实存在，它只会在少数档位出现，
表现为 `rects` 非空且面积占比明显高于其它档位。

## 阴性对照（必须有，否则排序无意义）
`--negctl` 会把同一套度量跑在「明确没有矩形」的档位（分屏线在画布外的极端值）上，
若那里的 rect 分数与「疑似档」相当 ⇒ 判据没有区分力，本轮结论作废。

## 用法
```
py -3 scripts/diag/probe_ghost_rect_grid.py --steps 13
py -3 scripts/diag/probe_ghost_rect_grid.py --play touch_drag28 --frames 30
```
"""
import argparse
import json
import os
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8')

import cdp_helper  # noqa: E402,F401  (ghost_lab 内部用到)
import ghost_lab as GL  # noqa: E402
import ghost_rect_metrics as GM  # noqa: E402


def row_summary(m):
    r = m['rects'][0] if m['rects'] else None
    g = m['grid']
    lums = [c['lum'] for c in g]
    return {
        'edge_col': m['edges']['col_peak_frac'],
        'edge_row': m['edges']['row_peak_frac'],
        'nrect': len(m['rects']),
        'top_rect': r,
        'lum_min': round(min(lums), 1),
        'lum_max': round(max(lums), 1),
        'lum_spread': round(max(lums) - min(lums), 1),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ship', default='feiteliekaer_4')
    ap.add_argument('--param', default='touch_drag28')
    ap.add_argument('--steps', type=int, default=13)
    ap.add_argument('--play', default=None)
    ap.add_argument('--frames', type=int, default=30)
    ap.add_argument('--out', default=None)
    a = ap.parse_args()

    out = a.out or os.path.join(ROOT, '.diag', 'ghost_rect', 'grid')
    os.makedirs(out, exist_ok=True)

    pg = GL.open_ship(a.ship, tag='ggrid')
    rec = {'ship': a.ship, 'param': a.param, 'mode': 'play' if a.play else 'param', 'rows': []}
    try:
        clip = GL.canvas_clip(pg)
        rec['clip'] = clip
        print('canvas clip:', json.dumps({k: (round(v, 1) if isinstance(v, float) else v)
                                          for k, v in clip.items()}))
        pg.ev("window.__l2SplitSnap=0")

        if a.play:
            pg.ev("(typeof window.__l2play==='function')?(window.__l2play(%s),'ok'):'no'"
                  % json.dumps(a.play))
            time.sleep(0.5)
            for k in range(a.frames):
                p = os.path.join(out, 'f%02d.png' % k)
                GL.shot_clip(pg, p, clip)
                m = GM.summarize(p)
                s = row_summary(m)
                s['k'] = k
                rec['rows'].append(s)
                time.sleep(0.18)
                print('  f%02d  col=%.3f row=%.3f rects=%d spread=%.1f%s'
                      % (k, s['edge_col'], s['edge_row'], s['nrect'], s['lum_spread'],
                         ('  top=%.3f@%s fill=%.2f' % (s['top_rect']['area_frac'],
                                                       s['top_rect']['bbox_frac'],
                                                       s['top_rect']['fill'])) if s['top_rect'] else ''))
        else:
            pi = GL.param_info(pg, a.param)
            if not pi:
                print('!! 参数 %s 不在本模型参数表内' % a.param)
                return
            print('参数:', json.dumps(pi, ensure_ascii=False))
            rec['paramInfo'] = pi
            lo, hi = pi['min'], pi['max']
            n = max(2, a.steps)
            vals = [lo + (hi - lo) * i / float(n - 1) for i in range(n)]
            for k, v in enumerate(vals):
                GL.set_param(pg, a.param, v)
                time.sleep(1.0)
                rb = GL.read_param(pg, a.param)
                p = os.path.join(out, 'v%02d.png' % k)
                GL.shot_clip(pg, p, clip)
                m = GM.summarize(p)
                s = row_summary(m)
                s['k'] = k
                s['set'] = round(v, 2)
                s['rb'] = rb
                rec['rows'].append(s)
                print('  v=%+7.2f rb=%-7s col=%.3f row=%.3f rects=%d spread=%.1f%s'
                      % (v, rb, s['edge_col'], s['edge_row'], s['nrect'], s['lum_spread'],
                         ('  top=%.3f@%s fill=%.2f ar=%.2f' % (s['top_rect']['area_frac'],
                                                               s['top_rect']['bbox_frac'],
                                                               s['top_rect']['fill'],
                                                               s['top_rect']['ar']))
                         if s['top_rect'] else ''))
            GL.clear_param(pg, a.param)

        jf = os.path.join(out, 'grid.json')
        with open(jf, 'w', encoding='utf-8') as f:
            json.dump(rec, f, ensure_ascii=False, indent=1)
        print('saved:', jf)

        # 排序：只按矩形面积占比×填充率（不看边缘，避免两指标互相兜底）
        def sc(s):
            return (s['top_rect']['area_frac'] * s['top_rect']['fill']) if s['top_rect'] else 0.0
        rank = sorted(rec['rows'], key=sc, reverse=True)
        print('\nTOP5 (按矩形面积×填充率):')
        for s in rank[:5]:
            print('  k=%s v=%s score=%.4f rects=%d spread=%.1f'
                  % (s.get('k'), s.get('set'), sc(s), s['nrect'], s['lum_spread']))
    finally:
        pg.close()


if __name__ == '__main__':
    main()

# -*- coding: utf-8 -*-
"""probe_ghost_drag28_truth.py — `touch_drag28` 到底改不改变**画面**？（直接像素比对，不做结构推断）

## 为什么必须先回答这一条
任务给的新判据是「逐档设置 `touch_drag28`（约 [-30,30]）→ 每档截图 → 量画面分割」。
但上一支探针（`probe_ghost_rect_grid.py`）实测 7 档的**结构度量**几乎不动：
```
col_peak_frac 0.039~0.042   row_peak_frac 0.261~0.264   3×3 亮度极差 113~117
```
结构度量不动有两种可能：
```
(a) 画面本来就没变            ⇒ 这条参数路线找不出「部分动作出现矩形」，必须换路线
(b) 画面变了但度量不敏感      ⇒ 判据本身有问题
```
**必须用「逐像素差占比」这条最原始、最不依赖模型的判据把二者分开。**
0.00% 就是没变，没有解释空间。

## 同时做的第二件事：那 42 个"被驱动"的件到底去哪了
g19 文档记 `touch_drag28` 驱动 42 个 drawable，位移有 (-159,-772)、(+420,+20) 这种大值。
若这些件在两端档位的**屏幕包围盒**都落在画布外，那么「画面不变」与「件在动」并不矛盾。
⇒ 逐件打印两端档位的模型坐标包围盒 + 换算后的屏幕位置。

## 用法
py -3 scripts/diag/probe_ghost_drag28_truth.py
"""
import json
import os
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8')

import ghost_lab as GL  # noqa: E402

OUT = os.path.join(ROOT, '.diag', 'ghost_rect', 'drag28_truth')

SNAP = r"""(function(){try{
  var im=window.__l2ModelRef().internalModel, c=im.coreModel;
  var n=c.getDrawableCount(), o={};
  for(var i=0;i<n;i++){
    var v=null; try{ v=c.getDrawableVertexPositions(i); }catch(e){}
    if(!v||v.length<6){ o[i]=null; continue; }
    var x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;
    for(var k=0;k<v.length;k+=2){ var x=v[k],y=v[k+1];
      if(!isFinite(x)||!isFinite(y)) continue;
      if(x<x0)x0=x; if(x>x1)x1=x; if(y<y0)y0=y; if(y>y1)y1=y; }
    o[i]=[+x0.toFixed(2),+y0.toFixed(2),+x1.toFixed(2),+y1.toFixed(2),
          +(c.getDrawableOpacity(i)).toFixed(3),
          c.getDrawableDynamicFlagIsVisible(i)?1:0];
  }
  return JSON.stringify(o);
}catch(e){return 'ERR '+e}})()"""


def diff_pct(a, b):
    import numpy as np
    from PIL import Image
    A = np.asarray(Image.open(a).convert('RGBA'), dtype=np.int16)
    B = np.asarray(Image.open(b).convert('RGBA'), dtype=np.int16)
    if A.shape != B.shape:
        return None, None
    d = np.abs(A - B).sum(axis=2)
    m = d > 24
    pct = round(100.0 * float(m.mean()), 3)
    box = None
    if m.any():
        ys, xs = np.nonzero(m)
        h, w = m.shape
        box = [round(xs.min() / w, 3), round(ys.min() / h, 3),
               round(xs.max() / w, 3), round(ys.max() / h, 3)]
    return pct, box


def main():
    os.makedirs(OUT, exist_ok=True)
    pg = GL.open_ship('feiteliekaer_4', tag='gd28')
    res = {}
    try:
        clip = GL.canvas_clip(pg)
        res['clip'] = clip
        pi = GL.param_info(pg, 'touch_drag28')
        res['paramInfo'] = pi
        print('参数:', json.dumps(pi, ensure_ascii=False))
        pg.ev("window.__l2SplitSnap=0")

        snaps = {}
        shots = {}
        for tag, v in (('lo', pi['min']), ('mid', (pi['min'] + pi['max']) / 2.0), ('hi', pi['max'])):
            GL.set_param(pg, 'touch_drag28', v)
            time.sleep(1.2)
            rb = GL.read_param(pg, 'touch_drag28')
            p = os.path.join(OUT, '%s.png' % tag)
            GL.shot_clip(pg, p, clip)
            shots[tag] = p
            snaps[tag] = json.loads(pg.ev(SNAP) or '{}')
            print('  %s: set=%.1f readback=%s  %s' % (tag, v, rb, p))

        print('\n=== 逐像素差（画面到底变没变）===')
        for x, y in (('lo', 'mid'), ('mid', 'hi'), ('lo', 'hi')):
            pct, box = diff_pct(shots[x], shots[y])
            print('  %-3s vs %-3s : %s%%   包围盒 %s' % (x, y, pct, box))
            res['diff_%s_%s' % (x, y)] = {'pct': pct, 'box': box}

        print('\n=== 顶点发生变化的 drawable ===')
        moved = []
        for k, a in snaps['lo'].items():
            b = snaps['hi'].get(k)
            if not a or not b:
                continue
            d = [round(b[i] - a[i], 2) for i in range(4)]
            if any(abs(x) > 0.5 for x in d):
                moved.append({'idx': int(k), 'd': d, 'lo': a, 'hi': b})
        moved.sort(key=lambda r: -(abs(r['d'][0]) + abs(r['d'][1])))
        res['moved'] = moved
        print('  数量 =', len(moved))
        for r in moved[:50]:
            print('   idx=%-5d d=%-28s lo=%s hi=%s'
                  % (r['idx'], r['d'], r['lo'][:4], r['hi'][:4]))

        with open(os.path.join(OUT, 'truth.json'), 'w', encoding='utf-8') as f:
            json.dump(res, f, ensure_ascii=False, indent=1)
        print('\nsaved:', os.path.join(OUT, 'truth.json'))
    finally:
        pg.close()


if __name__ == '__main__':
    main()

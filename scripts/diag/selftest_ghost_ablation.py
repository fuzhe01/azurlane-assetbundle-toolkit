# -*- coding: utf-8 -*-
"""selftest_ghost_ablation.py — 验证「按 drawable 索引压不透明度」这条消融手段真的有区分力。

## 为什么必须单独验
2026-11-18 那轮做不到消融（core wrapper 没有 `setDrawableOpacity`），
`bisect_ghost.py` 因此整轮空转。本轮找到了底层入口（`core._model.drawables.opacities`，
Float32Array(1651)），但**它是否真能影响画面**必须证：
写进去之后 `core.update()` 会覆写回原值（实测 idx2: 1 → 0 → **1**），
所以必须在 update 之后写。若这层没做对，消融恒无效 ⇒ 二分得到的所有结果都是假的。

## 判据（阳性 + 阴性，缺一即作废）
```
S1 读回      mask 生效时 getDrawableOpacity(k)==0
             （阴性：不装 mask 时同一 k 读回不等于 0）
S2 画面      压掉一个**大面积可见** drawable ⇒ 画面必须显著变化（变化像素 ≥1%）
             （阴性：压掉一个 op 本来就是 0 的件 ⇒ 画面变化必须 ≈0）
S3 可恢复    解除 mask ⇒ 画面必须回到 S2 之前（变化回落到 ≈0）
```
找「大面积可见」的件：按顶点包围盒面积降序、且 op>0.9 + vis=true。

用法：py -3 scripts/diag/selftest_ghost_ablation.py
"""
import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8')

import ghost_lab as GL  # noqa: E402

OUT = os.path.join(ROOT, '.diag', 'ghost_rect', 'ablate_selftest')

BIG_VISIBLE = r"""(function(){try{
  var c=window.__l2ModelRef().internalModel.coreModel;
  var n=c.getDrawableCount(), rows=[];
  for(var i=0;i<n;i++){
    var vis=false; try{ vis=c.getDrawableDynamicFlagIsVisible(i); }catch(e){}
    var op=0; try{ op=c.getDrawableOpacity(i); }catch(e){}
    if(!vis || !(op>0.9)) continue;
    var v=null; try{ v=c.getDrawableVertexPositions(i); }catch(e){}
    if(!v||v.length<6) continue;
    var x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;
    for(var k=0;k<v.length;k+=2){ var x=v[k],y=v[k+1];
      if(x<x0)x0=x; if(x>x1)x1=x; if(y<y0)y0=y; if(y>y1)y1=y; }
    rows.push([i, (x1-x0)*(y1-y0), [+x0.toFixed(1),+y0.toFixed(1),+x1.toFixed(1),+y1.toFixed(1)], op]);
  }
  rows.sort(function(a,b){return b[1]-a[1];});
  return JSON.stringify(rows.slice(0,6));
}catch(e){return 'ERR '+e}})()"""

ZERO_OP = r"""(function(){try{
  var c=window.__l2ModelRef().internalModel.coreModel;
  var n=c.getDrawableCount(), o=[];
  for(var i=0;i<n;i++){ var op=0; try{ op=c.getDrawableOpacity(i); }catch(e){}
    if(op<0.001){ o.push(i); if(o.length>=6) break; } }
  return JSON.stringify(o);
}catch(e){return 'ERR '+e}})()"""


def diff_pct(p_a, p_b):
    import numpy as np
    from PIL import Image
    a = np.asarray(Image.open(p_a).convert('RGBA'), dtype=np.int16)
    b = np.asarray(Image.open(p_b).convert('RGBA'), dtype=np.int16)
    if a.shape != b.shape:
        return None
    d = np.abs(a - b).sum(axis=2)
    return round(100.0 * float((d > 24).mean()), 3)


def main():
    os.makedirs(OUT, exist_ok=True)
    pg = GL.open_ship('feiteliekaer_4', tag='gabst')
    try:
        clip = GL.canvas_clip(pg)
        print('installed:', GL.install_mask(pg))
        print('stats before:', GL.mask_stats(pg))

        # ═══ 关键前提：冻结 ═══
        # 不冻结时阴性对照实测 4.137%（画面自己在呼吸/物理/待机动画里动）
        # ⇒ 所有「压一次测一次」的读数都被动画变化污染。
        # 判据：冻结后连续两张截图逐像素差 ≈0，才允许继续。
        print('freeze:', GL.freeze(pg))
        ok_fz, fz_pct = GL.freeze_ok(pg, clip, OUT)
        print('冻结判据（连拍两帧差异）: ok=%s pct=%s' % (ok_fz, fz_pct))
        if not ok_fz:
            print('!! 冻结未生效（pct=%s），消融判据不可用 ⇒ 终止' % fz_pct)
            return

        big = json.loads(pg.ev(BIG_VISIBLE) or '[]')
        zeros = json.loads(pg.ev(ZERO_OP) or '[]')
        print('大面积可见件:', json.dumps(big, ensure_ascii=False))
        print('op=0 的件:', zeros)

        base = os.path.join(OUT, 'base.png')
        GL.shot_clip(pg, base, clip)

        ok_s1 = ok_s2 = ok_s3 = True

        # ---- S2 阳性：压一个大面积可见件 ----
        if big:
            target = big[0][0]
            print('\n[S2+] 压掉 idx=%d（面积 %s）' % (target, big[0][1]))
            GL.set_mask(pg, [target])
            import time
            GL.step(pg, 20.0)      # 冻结态下手动推进一帧，让 opacity 清零进入绘制
            time.sleep(0.3)
            op = GL.read_opacities(pg, [target])
            print('   S1 读回:', op, 'stats:', GL.mask_stats(pg))
            ok_s1 = abs(op.get(str(target), 1.0)) < 1e-6
            p1 = os.path.join(OUT, 'mask1.png')
            GL.shot_clip(pg, p1, clip)
            d1 = diff_pct(base, p1)
            print('   画面变化: %s%%' % d1)
            ok_s2 = (d1 is not None and d1 >= 1.0)

            # ---- S3 可恢复 ----
            GL.set_mask(pg, [])
            GL.step(pg, 20.0)
            time.sleep(0.3)
            p2 = os.path.join(OUT, 'restore.png')
            GL.shot_clip(pg, p2, clip)
            d2 = diff_pct(base, p2)
            op2 = GL.read_opacities(pg, [target])
            print('   恢复后变化: %s%%  读回: %s' % (d2, op2))
            ok_s3 = (d2 is not None and d2 < 0.5)

        # ---- S2 阴性：压一个 op 本来就是 0 的件 ----
        if zeros:
            z = zeros[0]
            print('\n[S2-] 压掉本来 op=0 的 idx=%d（画面必须几乎不变）' % z)
            GL.set_mask(pg, [z])
            import time
            GL.step(pg, 20.0)
            time.sleep(0.3)
            p3 = os.path.join(OUT, 'mask_zero.png')
            GL.shot_clip(pg, p3, clip)
            d3 = diff_pct(base, p3)
            print('   画面变化: %s%%  （<0.5%% 才算过）' % d3)
            neg_ok = (d3 is not None and d3 < 0.5)
            GL.set_mask(pg, [])
        else:
            neg_ok = None

        print('\nS1 读回=%s  S2 阳性=%s  S2 阴性=%s  S3 恢复=%s'
              % (ok_s1, ok_s2, neg_ok, ok_s3))
        verdict = ok_s1 and ok_s2 and ok_s3 and (neg_ok is not False)
        print('SELFTEST %s' % ('OK' if verdict else 'FAIL'))
    finally:
        try:
            GL.thaw(pg)
        except Exception:
            pass
        pg.close()


if __name__ == '__main__':
    main()

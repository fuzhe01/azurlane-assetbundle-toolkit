# -*- coding: utf-8 -*-
"""probe_ghost_uv_density.py — 用「纹理密度异常」找「矩形里装着一个缩小的人」。

## 判据的由来（不是猜的）
一个正常的 Live2D drawable：屏幕面积与 UV 面积大致成比例（同一张图按原比例铺）。
如果某件**把大块 UV 压进很小的屏幕矩形**，它就是把「一大片图」缩着画 ⇒
画面表现就是「一个小矩形里装着缩小的一份内容」——正是用户描述的灰虚影矩形。

2026-11-18 的文档已记录过同一个特征（856/857：UV 499×889 → 屏幕 350×207，压缩到 23%），
但那轮把它当「模糊」解释掉了，没当成「定位缩小人」的判据。

## 定义
```
uvFrac   = UV 面积（归一化到 0..1，即占整张贴图的比例）
scrFrac  = 屏幕面积 / 画布面积
density  = scrFrac / uvFrac        「每单位 UV 占了多少屏幕」
模型基线 = density 的中位数
异常件   = density 显著低于基线（< 基线 × 0.35）且 uvFrac 不小（> 0.02）
          ⇒ 大片图被塞进小屏幕 = 缩小绘制
```

## 判据自检（必须做，否则又是「无区分力的判据」）
统计全模型的 density 分布；若分布是单峰且尾部很薄，说明没有这类件。
若有明显的低密度长尾，逐个报出来。

用法：py -3 scripts/diag/probe_ghost_uv_density.py
"""
import json
import os
import sys
import statistics

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8')

import ghost_lab as GL  # noqa: E402

OUT = os.path.join(ROOT, '.diag', 'ghost_rect', 'uvdens')

DUMP = r"""(function(){try{
  var c=window.__l2ModelRef().internalModel.coreModel;
  var n=c.getDrawableCount();
  var cw=c.getCanvasWidth(), ch=c.getCanvasHeight();
  var o=[];
  for(var i=0;i<n;i++){
    var v=null,uv=null;
    try{ v=c.getDrawableVertexPositions(i); }catch(e){}
    try{ uv=c.getDrawableVertexUvs(i); }catch(e){}
    if(!v||v.length<6||!uv||uv.length<6){ continue; }
    var x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;
    for(var k=0;k<v.length;k+=2){var x=v[k],y=v[k+1];
      if(!isFinite(x)||!isFinite(y))continue;
      if(x<x0)x0=x; if(x>x1)x1=x; if(y<y0)y0=y; if(y>y1)y1=y;}
    var u0=1e9,w0=1e9,u1=-1e9,w1=-1e9;
    for(var k2=0;k2<uv.length;k2+=2){var u=uv[k2],w=uv[k2+1];
      if(!isFinite(u)||!isFinite(w))continue;
      if(u<u0)u0=u; if(u>u1)u1=u; if(w<w0)w0=w; if(w>w1)w1=w;}
    var sw=(x1-x0), sh=(y1-y0);
    var uw=(u1-u0), wh=(w1-w0);
    if(!(sw>0)||!(sh>0)||!(uw>0)||!(wh>0)) continue;
    var op=0,vis=0,mc=0;
    try{ op=c.getDrawableOpacity(i); }catch(e){}
    try{ vis=c.getDrawableDynamicFlagIsVisible(i)?1:0; }catch(e){}
    try{ var _m=c.getDrawableMaskCounts(i); mc=(typeof _m==='number')?_m:Number(_m[i]); }catch(e){}
    o.push([i, String(c.getDrawableId(i)),
            +(sw/cw).toFixed(5), +(sh/ch).toFixed(5),
            +uw.toFixed(5), +wh.toFixed(5),
            +op.toFixed(3), vis, mc,
            +u0.toFixed(4), +w0.toFixed(4)]);
  }
  return JSON.stringify({canvasW:cw, canvasH:ch, rows:o});
}catch(e){return 'ERR '+e}})()"""


def main():
    os.makedirs(OUT, exist_ok=True)
    pg = GL.open_ship('feiteliekaer_4', tag='guv')
    try:
        d = json.loads(pg.ev(DUMP) or '{}')
        rows = d.get('rows', [])
        print('canvas %sx%s  drawable(有 UV) %d' % (d.get('canvasW'), d.get('canvasH'), len(rows)))

        recs = []
        for r in rows:
            idx, name, swf, shf, uw, wh, op, vis, mc, u0, w0 = r
            scr = swf * shf
            uva = uw * wh
            if scr <= 0 or uva <= 0:
                continue
            recs.append({'idx': idx, 'name': name, 'scr': scr, 'uv': uva,
                         'dens': scr / uva, 'op': op, 'vis': vis, 'mc': mc,
                         'ar_s': swf / max(1e-9, shf), 'ar_u': uw / max(1e-9, wh)})

        dens = [x['dens'] for x in recs]
        med = statistics.median(dens)
        print('密度中位数 = %.4f   最小 = %.4f   最大 = %.4f' % (med, min(dens), max(dens)))

        # 低密度长尾 = 「大图塞进小屏幕」
        cand = [x for x in recs
                if x['uv'] > 0.02 and x['dens'] < med * 0.35 and x['op'] > 0.02 and x['vis'] == 1]
        cand.sort(key=lambda x: x['dens'])
        print('\n低密度候选（uv>2%%、density<基线×0.35、可见、op>0.02）: %d 件' % len(cand))
        for x in cand[:25]:
            print('  idx=%-5d %-12s uv=%.4f scr=%.5f dens=%.3f op=%-6s mask=%s arUV=%.2f arScr=%.2f'
                  % (x['idx'], x['name'], x['uv'], x['scr'], x['dens'], x['op'],
                     x['mc'], x['ar_u'], x['ar_s']))

        # 另一条独立判据：UV 长宽比与屏幕长宽比严重不符（拉伸/压缩）
        stretch = [x for x in recs
                   if x['op'] > 0.02 and x['vis'] == 1
                   and (x['ar_u'] / max(1e-9, x['ar_s'])) > 3.0 or
                   (x['op'] > 0.02 and x['vis'] == 1
                    and x['ar_u'] / max(1e-9, x['ar_s']) < 0.33 and x['ar_u'] > 0.2)]
        print('\n长宽比失真候选: %d 件' % len(stretch))
        for x in stretch[:10]:
            print('  idx=%-5d %-12s arUV=%.2f arScr=%.2f ratio=%.2f'
                  % (x['idx'], x['name'], x['ar_u'], x['ar_s'],
                     x['ar_u'] / max(1e-9, x['ar_s'])))

        with open(os.path.join(OUT, 'uvdens.json'), 'w', encoding='utf-8') as f:
            json.dump({'median_density': med, 'candidates': cand[:200],
                       'stretch': stretch[:200], 'n': len(recs)}, f,
                      ensure_ascii=False, indent=1)
        print('\nsaved:', os.path.join(OUT, 'uvdens.json'))
    finally:
        pg.close()


if __name__ == '__main__':
    main()

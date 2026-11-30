#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""probe_split_alias_tex.py — 决定性问题：分屏线 drawable 的**纹理原始像素**是阶梯的吗？

背景：`probe_split_alias_recon.py` 已确认
  · 唯一候选 = drawable 632 / ArtMesh858，7.31 × 27.24 vp，opacity 1，maskCount **0**
  · UV 只覆盖 19×18 texel，被拉伸 ~70 倍成贯穿全高
  · gl.SAMPLES = 4（MSAA 已生效）
⇒ 「MSAA 不作用于纹理内容」「maskCount=0 与 mask RT 无关」两条限定已成立。
本探针取 632 的**贴图原始 alpha 剖面**：若 19 列 texel 里 alpha 就是台阶，则锯齿在源数据，
改任何渲染参数都无法根治。

只输出数字。结果写 .diag/splitalias/tex.json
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

import cdp_helper  # noqa: E402

BASE = os.environ.get('GALLERY_BASE', 'http://127.0.0.1:8777/gallery_v2')
OUT = os.path.join(ROOT, '.diag', 'splitalias')

# 从 PIXI 纹理拿原始 image/canvas，用 2D canvas 采样 UV 窗口
DUMP = r"""
(function(){
  var mm = window.__l2ModelRef && window.__l2ModelRef();
  if(!mm) return JSON.stringify({err:'NO_MODEL'});
  var im = mm.internalModel, rnd = im.renderer, cm = im.coreModel;
  var mo = cm._model || cm, d = mo.drawables;
  var D = 632;
  var ti = d.textureIndices[D];
  var tex = rnd._textures[ti];
  if(!tex) return JSON.stringify({err:'NO_TEXTURE', slot:ti});
  /* PIXI v6: tex 是 PIXI.Texture；原始源在 tex.baseTexture.resource.source */
  var src = null, kind = null;
  try{
    var bt = tex.baseTexture || (tex.baseTexture_);
    var res = bt && (bt.resource || bt._resource);
    src = res && (res.source || res.image || res.bitmap || res);
    kind = src ? (src.tagName || src.constructor && src.constructor.name || typeof src) : null;
    if(src && src.width === undefined && src.naturalWidth !== undefined){ kind = kind + '/img'; }
  }catch(e){ return JSON.stringify({err:'SRC_'+String(e)}); }
  if(!src) return JSON.stringify({err:'NO_SRC', kind:kind});

  var sw = src.width || src.naturalWidth, sh = src.height || src.naturalHeight;
  /* 采样 UV 窗口：顶点 UV 的 min/max（v 轴要按 Cubism 的翻转约定试两种） */
  var uv = d.vertexUvs[D];
  var us=[], vs=[];
  for(var i=0;i<uv.length;i+=2){ us.push(uv[i]); vs.push(uv[i+1]); }
  var u0=Math.min.apply(null,us), u1=Math.max.apply(null,us);
  var v0=Math.min.apply(null,vs), v1=Math.max.apply(null,vs);
  var out = {slot:ti, kind:kind, texW:sw, texH:sh,
             uRange:[+u0.toFixed(5),+u1.toFixed(5)],
             vRange:[+v0.toFixed(5),+v1.toFixed(5)],
             pxU:Math.round((u1-u0)*sw), pxV:Math.round((v1-v0)*sh),
             rows:null};
  /* 把 src 画进 2D canvas 取像素 */
  var cv = document.createElement('canvas');
  cv.width = sw; cv.height = sh;
  var ct = cv.getContext('2d', {willReadFrequently:true});
  try{ ct.drawImage(src, 0, 0); }catch(e){ return JSON.stringify({err:'DRAW_'+String(e), info:out}); }
  /* 沿 u 方向扫（跨线方向就是 u 方向，因为窄边是 w），取 v 中位那一行 */
  var py = Math.floor(((v0+v1)/2) * sh);
  var x0 = Math.floor(u0*sw), x1 = Math.ceil(u1*sw);
  var prof = [];
  for(var x=x0; x<=x1 && x<sw; x++){
    var px = ct.getImageData(x, py, 1, 1).data;
    prof.push([px[0],px[1],px[2],px[3]]);
  }
  out.rowY = py; out.x0 = x0; out.x1 = x1;
  out.prof = prof;
  /* 也取 v 方向剖面（确认长边方向是否渐变） */
  var cx = Math.floor(((u0+u1)/2) * sw);
  var y0 = Math.floor(v0*sh), y1 = Math.ceil(v1*sh);
  var profV = [];
  for(var y=y0; y<=y1 && y<sh; y++){
    var p2 = ct.getImageData(cx, y, 1, 1).data;
    profV.push([p2[0],p2[1],p2[2],p2[3]]);
  }
  out.colX = cx; out.y0 = y0; out.y1 = y1;
  out.profV = profV;
  return JSON.stringify(out);
})()
"""


def ev(pg, expr, n=3, pause=2.0):
    for i in range(n):
        try:
            return pg.ev(expr)
        except Exception as e:  # noqa: BLE001
            print('    ev retry(%d): %s' % (i, str(e)[:80]))
            time.sleep(pause)
    return None


READY = ("JSON.stringify({ok:String(window.__l2ShipParamOk===true),"
         "ref:!!(window.__l2ModelRef&&window.__l2ModelRef())})")


def wait_ready(pg, tries=120):
    for _ in range(tries):
        time.sleep(1.0)
        try:
            j = json.loads(pg.ev(READY) or '{}')
            if j.get('ok') == 'true' and j.get('ref'):
                return True
        except Exception:
            pass
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ship', default='ougen_8')
    ap.add_argument('--win', default='1400,1000')
    a = ap.parse_args()
    win = tuple(int(v) for v in a.win.split(','))
    os.makedirs(OUT, exist_ok=True)

    pg = cdp_helper.open_page(BASE + '/index.html?ship=' + a.ship, win=win, tag='satex')
    try:
        if not wait_ready(pg):
            raise SystemExit('! 页面未就绪')
        time.sleep(3.0)
        r = ev(pg, DUMP)
        print('raw len:', len(r or ''))
        try:
            j = json.loads(r) if r else {}
        except Exception as e:  # noqa: BLE001
            print('parse fail:', str(e)[:120], (r or '')[:300])
            return 1
        if j.get('err'):
            print('DUMP ERR:', json.dumps(j, ensure_ascii=False)[:400])
            return 1
        meta = {k: v for k, v in j.items() if k not in ('prof', 'profV')}
        print('\n== 纹理窗口 ==')
        print(json.dumps(meta, ensure_ascii=False))
        prof = j.get('prof') or []
        profV = j.get('profV') or []
        print('\n== 跨线方向（u）alpha 剖面，%d 列 ==' % len(prof))
        for i, p in enumerate(prof):
            print('   x=%-4d rgba=(%3d,%3d,%3d,%3d)' % (j['x0'] + i, p[0], p[1], p[2], p[3]))
        print('\n== 沿线方向（v）alpha 剖面，%d 行 ==' % len(profV))
        step = max(1, len(profV) // 20)
        for i in range(0, len(profV), step):
            p = profV[i]
            print('   y=%-4d rgba=(%3d,%3d,%3d,%3d)' % (j['y0'] + i, p[0], p[1], p[2], p[3]))
        with open(os.path.join(OUT, 'tex.json'), 'w', encoding='utf-8') as f:
            json.dump(j, f, ensure_ascii=False, indent=1)
        print('\n写出:', os.path.join(OUT, 'tex.json'))
    finally:
        try:
            pg.close()
        except Exception:
            pass
    return 0


if __name__ == '__main__':
    sys.exit(main())

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""probe_split_alias_recon.py — ougen_8 分屏线：先确认「线在不在画布内」+ 绘制体身份 + 现状 alpha 剖面。

只输出数字，不把图送进上下文。结果写 .diag/splitalias/recon.json

判据（本探针只做定位，不做结论）：
  · pinOk     ：__l2DragTarget['Param373']=v 后 core 里读回 == v（±0.01）
  · lineCols  ：每一行 alpha 剖面上「最强落差」的 x，用于判断线是否竖直/斜、是否在画布内
  · d632      ：drawable 632 的 id / opacity / maskCount / textureIndex / vp 包围盒
用法：
  py -3 scripts/diag/probe_split_alias_recon.py --pins 0,4,9.42,14,20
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

# ---- 注入：hook drawModel，取一帧 RGBA；提供 pin / 取样 / 剖面 ----
INSTALL = r"""
(function(){
  if(window.__rc) return 'already';
  var mm = window.__l2ModelRef && window.__l2ModelRef();
  if(!mm) return 'NO_MODEL';
  var im = mm.internalModel, rnd = im.renderer, cm = im.coreModel;
  var mo = cm._model || cm, d = mo.drawables;
  window.__rc = {waiters:[], frameN:0};
  window.__l2EnableIdleAuto = false;

  if(!rnd.__rcHooked){
    var orig = rnd.drawModel.bind(rnd);
    rnd.drawModel = function(){
      var out = orig.apply(rnd, arguments);
      window.__rc.frameN++;
      var w = window.__rc.waiters;
      if(w && w.length){
        var gl = rnd.gl;
        var W = gl.drawingBufferWidth, H = gl.drawingBufferHeight;
        var px = null;
        try{ px = new Uint8Array(W*H*4); gl.readPixels(0,0,W,H,gl.RGBA,gl.UNSIGNED_BYTE,px); }catch(e){ px=null; }
        var list = w.splice(0, w.length);
        list.forEach(function(fn){ try{ fn(px,W,H); }catch(e){} });
      }
      return out;
    };
    rnd.__rcHooked = true;
  }
  window.__rcNext = function(){
    return new Promise(function(res){ window.__rc.waiters.push(function(px,W,H){ res({px:px,W:W,H:H}); }); });
  };

  window.__rcInfo = function(){
    var gl = rnd.gl;
    var out = {aa:(gl.getContextAttributes?gl.getContextAttributes():null),
               samples:gl.getParameter(gl.SAMPLES)||0,
               bw:gl.drawingBufferWidth, bh:gl.drawingBufferHeight,
               maskN:rnd.getClippingMaskBufferSize?rnd.getClippingMaskBufferSize():null,
               dpr:window.devicePixelRatio,
               drawableCount:d.count,
               d632:null, slanted:[]};
    try{
      out.d632 = {id:String(d.ids[632]), op:+d.opacities[632].toFixed(4),
                  mc:(d.maskCounts?d.maskCounts[632]:null),
                  tex:d.textureIndices[632],
                  vp:Array.from(d.vertexPositions[632]).map(function(v){return +v.toFixed(4)}),
                  uv:Array.from(d.vertexUvs[632]).map(function(v){return +v.toFixed(5)})};
    }catch(e){ out.d632 = {err:String(e)}; }
    /* 找所有「窄长斜条」候选：顶点屏宽小、屏高大 */
    try{
      var best=[];
      for(var i=0;i<d.count;i++){
        var vp=d.vertexPositions[i]; if(!vp||vp.length<4) continue;
        var xs=[],ys=[];
        for(var k=0;k<vp.length;k+=2){ xs.push(vp[k]); ys.push(vp[k+1]); }
        var w=Math.max.apply(null,xs)-Math.min.apply(null,xs);
        var h=Math.max.apply(null,ys)-Math.min.apply(null,ys);
        if(h>15 && w<15 && (d.opacities[i]||0)>0.5){
          best.push({i:i, id:String(d.ids[i]), w:+w.toFixed(2), h:+h.toFixed(2),
                     op:+d.opacities[i].toFixed(3), mc:(d.maskCounts?d.maskCounts[i]:null)});
        }
      }
      out.slanted = best.slice(0,12);
    }catch(e){ out.slanted=[{err:String(e)}]; }
    return out;
  };

  /* 沿行取 alpha 剖面（alpha 通道即合成后不透明度；页面 backgroundAlpha=0）*/
  window.__rcProfile = function(rows){
    return window.__rcNext().then(function(f){
      if(!f.px) return {err:'NO_PX'};
      var W=f.W,H=f.H,px=f.px, out={W:W,H:H,rows:[]};
      for(var ri=0; ri<rows.length; ri++){
        var y = rows[ri]; if(y<1||y>=H) continue;
        var base=y*W, prof=[];
        for(var x=0;x<W;x++) prof.push(px[(base+x)*4+3]);
        /* 最强单列落差 */
        var bx=-1,bm=-1, xs=[];
        for(var x2=2;x2<W-2;x2++){
          var d1 = Math.abs(prof[x2+1]-prof[x2-1]);
          if(d1>bm){ bm=d1; bx=x2; }
        }
        /* 所有落差 > 12 的列（用于看有没有多条边）*/
        for(var x3=1;x3<W-1;x3++){ if(Math.abs(prof[x3+1]-prof[x3-1])>12) xs.push(x3); }
        out.rows.push({y:y, edge:bx, mag:bm,
                       nEdge:xs.length,
                       edgeLo: xs.length?xs[0]:null, edgeHi: xs.length?xs[xs.length-1]:null,
                       aMin:Math.min.apply(null,prof), aMax:Math.max.apply(null,prof),
                       prof: prof});
      }
      return out;
    });
  };
  return 'installed';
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
         "ref:!!(window.__l2ModelRef&&window.__l2ModelRef()),"
         "core:!!(window.__l2CoreRef&&window.__l2CoreRef())})")


def wait_ready(pg, tries=120):
    last = None
    for _ in range(tries):
        time.sleep(1.0)
        try:
            r = pg.ev(READY)
            last = r
            j = json.loads(r) if r else {}
            if j.get('ok') == 'true' and j.get('ref') and j.get('core'):
                print('  ready(%ds):' % 0, r)
                return True
        except Exception:
            pass
    print('  ! ready 超时，最后一次:', last)
    return False


PIN = r"""(()=>{try{
  window.__l2DragTarget = window.__l2DragTarget || Object.create(null);
  window.__l2DragTarget['Param373'] = %s;
  var cm = window.__l2ModelRef().internalModel.coreModel;
  var i = cm.getParameterIndex('Param373');
  return JSON.stringify({set:%s, idx:i, core: i<0?null:+cm.getParameterValueByIndex(i).toFixed(4)});
}catch(e){return JSON.stringify({err:String(e)})}})()"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ship', default='ougen_8')
    ap.add_argument('--win', default='1400,1000')
    ap.add_argument('--pins', default='0,4,9.42,14,20')
    ap.add_argument('--rows', default='0.15,0.3,0.45,0.6,0.75,0.9')
    a = ap.parse_args()
    win = tuple(int(v) for v in a.win.split(','))
    pins = [float(x) for x in a.pins.split(',')]
    rowfrac = [float(x) for x in a.rows.split(',')]
    os.makedirs(OUT, exist_ok=True)

    url = BASE + '/index.html?ship=' + a.ship
    pg = cdp_helper.open_page(url, win=win, tag='sarecon')
    try:
        if not wait_ready(pg):
            raise SystemExit('! 页面未就绪（__l2ShipParamOk）')
        time.sleep(2.0)
        inst = ev(pg, INSTALL)
        for _ in range(6):
            if inst == 'installed':
                break
            time.sleep(2.0)
            inst = ev(pg, INSTALL)
        print('  install:', inst)
        if inst != 'installed':
            raise SystemExit('! 注入失败: %s' % inst)
        time.sleep(1.0)
        info = ev(pg, 'JSON.stringify(window.__rcInfo())')
        print('\n== 画布 / drawable 信息 ==')
        print(info)
        try:
            jinfo = json.loads(info) if info else None
        except Exception:
            jinfo = {'raw': info}
        res = {'info': jinfo, 'pins': {}}

        # 先固定 pin 到中值，取一帧确定 H，再算行号
        ev(pg, PIN % (9.42, 9.42))
        time.sleep(2.5)
        probe0 = ev(pg, 'window.__rcProfile(%s).then(function(r){ return JSON.stringify({W:r.W,H:r.H}); })' % json.dumps([0]))
        print('  frame size:', probe0)
        dims = json.loads(probe0) if probe0 else {'W': 0, 'H': 0}
        H = dims.get('H') or 0
        rows = [int(round(f * (H - 1))) for f in rowfrac]

        for v in pins:
            r = ev(pg, PIN % (v, v))
            print('\n-- pin Param373 = %s -> %s' % (v, r))
            time.sleep(2.0)
            pr = ev(pg, 'window.__rcProfile(%s).then(function(o){'
                        'o.rows.forEach(function(r){ delete r.prof; });'
                        'return JSON.stringify(o); })' % json.dumps(rows), n=2, pause=3.0)
            if not pr:
                print('   profile FAILED')
                res['pins'][str(v)] = {'pin': r, 'err': 'PROFILE_FAILED'}
                continue
            o = json.loads(pr)
            res['pins'][str(v)] = {'pin': json.loads(r) if r and r.startswith('{') else r, 'rows': o.get('rows')}
            for rr in o.get('rows', []):
                print('   y=%-5d edge=%-5s mag=%-4s nEdge=%-3s span=[%s,%s] aMin=%s aMax=%s'
                      % (rr['y'], rr['edge'], rr['mag'], rr['nEdge'],
                         rr['edgeLo'], rr['edgeHi'], rr['aMin'], rr['aMax']))

        with open(os.path.join(OUT, 'recon.json'), 'w', encoding='utf-8') as f:
            json.dump(res, f, ensure_ascii=False, indent=1)
        print('\n写出:', os.path.join(OUT, 'recon.json'))
    finally:
        try:
            pg.close()
        except Exception:
            pass


if __name__ == '__main__':
    main()

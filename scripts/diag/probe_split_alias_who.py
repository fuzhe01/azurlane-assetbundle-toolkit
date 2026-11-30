#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""probe_split_alias_who.py — 谁才是「分屏线」：drawable 消融差分（opacity 1↔0）定位真实可见件。

用途：`probe_split_alias_recon.py` 找到的 632/ArtMesh858 有 4 顶点、maskCount 0、
纹理纯不透明 ⇒ 它的边是**几何边**。但用户看到的是「阶梯锯齿虚影」，
可能是另一件（例如作为 mask source 的细长件，或另一条窄带）。

判据：对候选 drawable 逐个做「opacity 1↔0」的整帧差分，
      maxDiff 越大 ⇒ 它占的可见面积越大；edgeCount>0 ⇒ 有清晰边缘。

只输出数字。结果写 .diag/splitalias/who.json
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

INSTALL = r"""
(function(){
  if(window.__wh) return 'already';
  var mm = window.__l2ModelRef && window.__l2ModelRef();
  if(!mm) return 'NO_MODEL';
  var im = mm.internalModel, rnd = im.renderer, cm = im.coreModel;
  var mo = cm._model || cm, d = mo.drawables;
  window.__wh = {waiters:[], frameN:0};
  window.__l2EnableIdleAuto = false;
  if(!rnd.__whHooked){
    var orig = rnd.drawModel.bind(rnd);
    rnd.drawModel = function(){
      var out = orig.apply(rnd, arguments);
      window.__wh.frameN++;
      var w = window.__wh.waiters;
      if(w && w.length){
        var gl = rnd.gl, W = gl.drawingBufferWidth, H = gl.drawingBufferHeight;
        var px = new Uint8Array(W*H*4);
        try{ gl.readPixels(0,0,W,H,gl.RGBA,gl.UNSIGNED_BYTE,px); }catch(e){ px=null; }
        var list = w.splice(0, w.length);
        list.forEach(function(fn){ try{ fn(px,W,H); }catch(e){} });
      }
      return out;
    };
    rnd.__whHooked = true;
  }
  window.__whNext = function(){
    return new Promise(function(res){ window.__wh.waiters.push(function(px,W,H){ res({px:px,W:W,H:H}); }); });
  };
  /* 候选：细长件 + mask source 里出现的 */
  window.__whCand = function(){
    var out = [], seen = {};
    for(var i=0;i<d.count;i++){
      var vp = d.vertexPositions[i]; if(!vp||vp.length<4) continue;
      var xs=[],ys=[];
      for(var k=0;k<vp.length;k+=2){ xs.push(vp[k]); ys.push(vp[k+1]); }
      var w=Math.max.apply(null,xs)-Math.min.apply(null,xs);
      var h=Math.max.apply(null,ys)-Math.min.apply(null,ys);
      if(h>=12 && w<=20 && (d.opacities[i]||0)>0.05){
        out.push({i:i, id:String(d.ids[i]), w:+w.toFixed(2), h:+h.toFixed(2),
                  op:+d.opacities[i].toFixed(3), mc:(d.maskCounts?d.maskCounts[i]:0),
                  verts:(vp.length/2), tex:d.textureIndices[i]});
      }
    }
    return out;
  };
  /* 单件消融：给一批 idx，逐个 1→0 取帧差，返回每件的像素覆盖 */
  window.__whSweep = function(idxs){
    var res = [];
    var i = 0;
    function step(){
      if(i >= idxs.length) return Promise.resolve(res);
      var k = idxs[i++];
      return window.__whNext().then(function(A){
        if(!A.px) return null;
        var bak = d.opacities[k];
        d.opacities[k] = 0;
        return window.__whNext().then(function(B){
          d.opacities[k] = bak;
          if(!B.px) return null;
          var W=A.W,H=A.H,n=0,minX=1e9,maxX=-1,minY=1e9,maxY=-1,sum=0,peak=0;
          for(var y=0;y<H;y++){
            var base=y*W;
            for(var x=0;x<W;x++){
              var o=(base+x)*4;
              var dl = Math.abs(((A.px[o]+A.px[o+1]+A.px[o+2])-(B.px[o]+B.px[o+1]+B.px[o+2]))/3);
              var da = Math.abs(A.px[o+3]-B.px[o+3]);
              var dd = dl>da?dl:da;
              if(dd > 6){ n++; sum+=dd; if(dd>peak)peak=dd;
                if(x<minX)minX=x; if(x>maxX)maxX=x; if(y<minY)minY=y; if(y>maxY)maxY=y; }
            }
          }
          res.push({i:k, n:n, peak:peak, mean: n? +(sum/n).toFixed(1):0,
                    box: n?[minX,minY,maxX,maxY]:null,
                    boxW: n?maxX-minX+1:0, boxH: n?maxY-minY+1:0,
                    W:W, H:H});
          return step();
        });
      });
    }
    return step();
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


PIN = r"""(()=>{try{
  window.__l2DragTarget = window.__l2DragTarget || Object.create(null);
  window.__l2DragTarget['Param373'] = %s;
  return 'ok';
}catch(e){return 'ERR'}})()"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ship', default='ougen_8')
    ap.add_argument('--win', default='1400,1000')
    ap.add_argument('--pin', type=float, default=9.42)
    a = ap.parse_args()
    win = tuple(int(v) for v in a.win.split(','))
    os.makedirs(OUT, exist_ok=True)

    pg = cdp_helper.open_page(BASE + '/index.html?ship=' + a.ship, win=win, tag='sawho')
    try:
        if not wait_ready(pg):
            raise SystemExit('! 页面未就绪')
        time.sleep(2.0)
        for _ in range(6):
            inst = ev(pg, INSTALL)
            if inst == 'installed':
                break
            time.sleep(2.0)
        print('install:', inst)
        print('pin   :', ev(pg, PIN % a.pin))
        time.sleep(2.5)

        cand = ev(pg, 'JSON.stringify(window.__whCand())')
        print('\n== 细长件候选 ==')
        jc = json.loads(cand or '[]')
        for c in jc:
            print('   %s' % json.dumps(c, ensure_ascii=False))

        idxs = [c['i'] for c in jc][:12]
        print('\n== 消融扫描 %s ==' % idxs)
        r = ev(pg, 'window.__whSweep(%s).then(function(r){return JSON.stringify(r);})' % json.dumps(idxs),
               n=2, pause=8.0)
        jr = json.loads(r or '[]')
        for x in jr:
            print('   %s' % json.dumps(x, ensure_ascii=False))
        with open(os.path.join(OUT, 'who.json'), 'w', encoding='utf-8') as f:
            json.dump({'cand': jc, 'sweep': jr}, f, ensure_ascii=False, indent=1)
        print('\n写出:', os.path.join(OUT, 'who.json'))
    finally:
        try:
            pg.close()
        except Exception:
            pass


if __name__ == '__main__':
    main()

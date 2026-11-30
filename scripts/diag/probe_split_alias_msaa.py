#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""probe_split_alias_msaa.py — C 手段：给 Cubism 的 mask RT 加多重采样（**纯探针注入，不改 index.html**）。

## 为什么要单独一支
`index.html` 是共享正本（还有别的会话在写），本轮为验证 C 曾两次改坏它（一次 `newline='\\n'`
写回把内容截断，一次补丁落到错误位置）。改为**只在探针里注入**后：
  · 页面正本零改动 ⇒ 无回滚风险
  · 结论不依赖产品代码 ⇒ 与「是否需要改产品」的决策解耦

## 原理（来自 vendor 源码，本文件末尾附行号）
```
CubismClippingManager_WebGL.setupClippingContext():
  gl.viewport(0,0,S,S)
  this._maskRenderTexture = this.getMaskRenderTexture()   ← texImage2D 建的单采样纹理 + FBO
  gl.bindFramebuffer(FRAMEBUFFER, this._maskRenderTexture)
  gl.clearColor(1,1,1,1); gl.clear(...)
  ...把每个 mask 件画进各自 layoutBounds 分格...
  gl.bindFramebuffer(FRAMEBUFFER, s_fbo)   ← 恢复
```
⇒ 注入点两个：
  · `getMaskRenderTexture()` 返回我们自己的 **MSAA FBO**（renderbufferStorageMultisample）
  · 拦截 `bindFramebuffer`：目标从 MS FBO 切走的那一刻 `blitFramebuffer` resolve 回原纹理 FBO

## 判据
- 有效：`edgeSoft` 从 0 变正（出现 0<v<255 的中间覆盖率）**且** `maxStep` 从 255 下降
- 阴性对照：不注入时 `edgeSoft=0`、`maxStep=255`（= base 基线）

用法：
```
py -3 scripts/diag/probe_split_alias_msaa.py --samples 4
py -3 scripts/diag/probe_split_alias_msaa.py --samples 4 --buf 4096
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

import cdp_helper  # noqa: E402

BASE = os.environ.get('GALLERY_BASE', 'http://127.0.0.1:8777/gallery_v2')
OUT = os.path.join(ROOT, '.diag', 'splitalias')

READY = ("JSON.stringify({ok:String(window.__l2ShipParamOk===true),"
         "ref:!!(window.__l2ModelRef&&window.__l2ModelRef())})")

PIN = r"""(()=>{try{
  window.__l2DragTarget = window.__l2DragTarget || Object.create(null);
  window.__l2DragTarget['Param373'] = 9.42;
  return 'ok';
}catch(e){return 'ERR:'+e}})()"""

# ---------------- 注入器：安装 mask RT 多重采样 ----------------
INSTALL = r"""
(function(SAMPLES){
  try{
    if(window.__msInstalled) return JSON.stringify({already:true});
    var m=window.__l2ModelRef&&window.__l2ModelRef();
    if(!m) return JSON.stringify({err:'NO_MODEL'});
    var rnd=m.internalModel.renderer;
    if(!rnd||!rnd.gl) return JSON.stringify({err:'NO_GL'});
    var gl=rnd.gl;
    var isGL2=(typeof WebGL2RenderingContext!=='undefined')&&(gl instanceof WebGL2RenderingContext);
    if(!isGL2) return JSON.stringify({err:'NOT_WEBGL2'});
    var cm=rnd._clippingManager;
    if(!cm||!cm.getMaskRenderTexture||!cm.setupClippingContext)
      return JSON.stringify({err:'NO_CLIPMGR'});

    var S=rnd.getClippingMaskBufferSize();
    var maxS=gl.getParameter(gl.MAX_SAMPLES)||0;
    var n=Math.min(SAMPLES,maxS);

    /* 1) 建 MS FBO */
    var msFbo=gl.createFramebuffer();
    var msRb=gl.createRenderbuffer();
    gl.bindRenderbuffer(gl.RENDERBUFFER, msRb);
    gl.renderbufferStorageMultisample(gl.RENDERBUFFER, n, gl.RGBA8, S, S);
    var rbS=gl.getRenderbufferParameter(gl.RENDERBUFFER, gl.RENDERBUFFER_SAMPLES)||0;
    gl.bindFramebuffer(gl.FRAMEBUFFER, msFbo);
    gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.RENDERBUFFER, msRb);
    var complete=(gl.checkFramebufferStatus(gl.FRAMEBUFFER)===gl.FRAMEBUFFER_COMPLETE);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    gl.bindRenderbuffer(gl.RENDERBUFFER, null);
    if(!complete||rbS<2) return JSON.stringify({err:'MS_FBO_BAD', complete:complete, samples:rbS});

    /* 2) getMaskRenderTexture 返回 MS FBO，同时让 vendor 建好它自己的纹理 FBO */
    var origGet=cm.getMaskRenderTexture.bind(cm);
    var realFbo=null;
    cm.getMaskRenderTexture=function(){
      try{ realFbo=origGet(); }catch(e){}
      return msFbo;
    };

    /* 3) 拦截 bindFramebuffer：从 MS FBO 切走时 resolve */
    var origBind=gl.bindFramebuffer.bind(gl);
    var pending=false, blits=0, errs=0, lastErr=null;
    gl.bindFramebuffer=function(target, fb){
      if((target===gl.FRAMEBUFFER||target===gl.DRAW_FRAMEBUFFER) && fb===msFbo){
        pending=true;
      }else if(pending && realFbo){
        pending=false;
        var rt=origBind(target, fb);
        try{
          origBind(gl.READ_FRAMEBUFFER, msFbo);
          origBind(gl.DRAW_FRAMEBUFFER, realFbo);
          gl.blitFramebuffer(0,0,S,S, 0,0,S,S, gl.COLOR_BUFFER_BIT, gl.NEAREST);
          origBind(gl.READ_FRAMEBUFFER, null);
          origBind(gl.DRAW_FRAMEBUFFER, null);
          blits++;
        }catch(e){ errs++; lastErr=String(e); }
        return rt;
      }
      return origBind(target, fb);
    };

    window.__msInstalled=true;
    window.__msDbg={installed:true, samples:rbS, S:S, maxSamples:maxS,
                    blits:function(){return blits;}, errs:function(){return errs;},
                    lastErr:function(){return lastErr;},
                    realFbo:function(){return !!realFbo;}};
    return JSON.stringify({ok:true, samples:rbS, S:S, complete:complete});
  }catch(e){ return JSON.stringify({err:String(e)}); }
})(%d)
"""

# ---------------- A 手段：运行时改 mask RT 尺寸（含强制重绘以建出新 FBO） ----------------
SETBUF = r"""
(function(sz){
  try{
    var m=window.__l2ModelRef&&window.__l2ModelRef();
    if(!m) return JSON.stringify({err:'NO_MODEL'});
    var rnd=m.internalModel.renderer;
    if(!rnd||!rnd._clippingManager) return JSON.stringify({err:'NO_CLIPMGR'});
    var before=rnd.getClippingMaskBufferSize();
    if(before===sz) return JSON.stringify({before:before, after:before, noop:true});
    rnd.setClippingMaskBufferSize(sz);
    var after=rnd.getClippingMaskBufferSize();
    var drew=0, fboOk=false;
    for(var i=0;i<8;i++){
      try{ rnd.drawModel(); drew++; }catch(e){}
      if(rnd._clippingManager && rnd._clippingManager._maskRenderTexture){ fboOk=true; break; }
    }
    return JSON.stringify({before:before, after:after, drew:drew, fboOk:fboOk});
  }catch(e){ return JSON.stringify({err:String(e)}); }
})(%d)
"""

# ---------------- 度量：逐 RT 行 ------------
MEASURE = r"""
(function(){
  var m=window.__l2ModelRef(); if(!m) return JSON.stringify({err:'NO_MODEL'});
  var im=m.internalModel, rnd=im.renderer;
  var cm=im.coreModel, mo=cm._model||cm, d=mo.drawables;
  var cmg=rnd._clippingManager, gl=rnd.gl;

  var ctx=null, ci=-1;
  for(var i=0;i<cmg._clippingContextListForMask.length;i++){
    var c=cmg._clippingContextListForMask[i];
    var ids=Array.from(c._clippingIdList||[]);
    for(var k=0;k<ids.length;k++){
      if(String(d.ids[ids[k]])==='FanMeng'){ ctx=c; ci=i; break; }
    }
    if(ctx) break;
  }
  if(!ctx) return JSON.stringify({err:'NO_FANMENG_CTX'});

  /* 强制绘制，保证 mask 内容是最新的 */
  for(var f=0; f<3; f++){ try{ rnd.drawModel(); }catch(e){ break; } }

  var S=rnd.getClippingMaskBufferSize();
  var lb=ctx._layoutBounds;
  var px0=Math.round(lb.x*S), py0=Math.round(lb.y*S);
  var W=Math.round(lb.width*S), H=Math.round(lb.height*S);
  if(px0+W>S) W=S-px0;
  if(py0+H>S) H=S-py0;

  /* 读「最终被绘制用的那张纹理 FBO」——注入后它是 resolve 的目标 */
  var fbo = cmg._maskRenderTexture;
  if(!fbo) return JSON.stringify({err:'NO_FBO', S:S, W:W, H:H});

  /* 若注入器在，读 realFbo；否则就是 fbo 自己 */
  var readTarget = (window.__msDbg && window.__msDbg.realFbo) ? null : fbo;
  /* 注入器没暴露 realFbo 对象，只能直接读 fbo —— 但 fbo 已被换成 MS FBO。
     这里改用 vendor 的 _colorBuffer 纹理（resolve 目标）做 FBO 读取。 */
  var cb = cmg._colorBuffer;
  var tmpFbo=null;
  if(window.__msInstalled && cb){
    tmpFbo=gl.createFramebuffer();
    gl.bindFramebuffer(gl.FRAMEBUFFER, tmpFbo);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, cb, 0);
    var ok=(gl.checkFramebufferStatus(gl.FRAMEBUFFER)===gl.FRAMEBUFFER_COMPLETE);
    if(!ok){ gl.bindFramebuffer(gl.FRAMEBUFFER,null); gl.deleteFramebuffer(tmpFbo); tmpFbo=null; }
    else { readTarget = tmpFbo; }
  }
  if(!readTarget) readTarget = fbo;

  gl.bindFramebuffer(gl.FRAMEBUFFER, readTarget);
  var buf=new Uint8Array(W*H*4), err=null;
  try{ gl.readPixels(px0,py0,W,H,gl.RGBA,gl.UNSIGNED_BYTE,buf); }catch(e){ err=String(e); }
  gl.bindFramebuffer(gl.FRAMEBUFFER, null);
  if(tmpFbo) gl.deleteFramebuffer(tmpFbo);
  if(err) return JSON.stringify({err:'READ_'+err, S:S, W:W, H:H});

  var CH=ctx._layoutChannelNo, comp=(CH<3?CH:3);
  var N=H;
  var xs=[], softs=[], maxSteps=[], nEdges=[];
  for(var r=0;r<N;r++){
    var base=r*W, first=-1, mx=0, soft=0, ne=0, prev=-1;
    for(var x=0;x<W;x++){
      var v=buf[(base+x)*4+comp];
      if(prev>=0){
        var dv=Math.abs(v-prev);
        if(dv>3){
          ne++; if(dv>mx) mx=dv;
          if(first<0){
            first=x;
            var lo=Math.max(0,x-2), hi=Math.min(W-1,x+2);
            for(var q=lo;q<=hi;q++){
              var vv=buf[(base+q)*4+comp];
              if(vv>4 && vv<251) soft++;
            }
          }
        }
      }
      prev=v;
    }
    if(first>=0){ xs.push(first); softs.push(soft); maxSteps.push(mx); nEdges.push(ne); }
  }
  if(xs.length<10) return JSON.stringify({err:'EDGE_TOO_FEW', n:xs.length, S:S, W:W, H:H});

  var diffs=[]; for(var q2=1;q2<xs.length;q2++) diffs.push(Math.abs(xs[q2]-xs[q2-1]));
  var sorted=diffs.slice().sort(function(a,b){return a-b});
  var med=sorted[Math.floor(sorted.length/2)];
  var zero=diffs.filter(function(v){return v===0}).length/diffs.length;
  var hist={}, hMax=0, hMode=0;
  for(var q3=0;q3<diffs.length;q3++){
    if(diffs[q3]===0) continue;
    hist[diffs[q3]]=(hist[diffs[q3]]||0)+1;
    if(hist[diffs[q3]]>hMax){ hMax=hist[diffs[q3]]; hMode=diffs[q3]; }
  }
  var runs=[], cur=1;
  for(var q4=0;q4<diffs.length;q4++){ if(diffs[q4]===0) cur++; else { runs.push(cur); cur=1; } }
  runs.push(cur); runs.sort(function(a,b){return a-b});
  var ss=softs.slice().sort(function(a,b){return a-b});
  var ms=maxSteps.slice().sort(function(a,b){return a-b});
  var up=gl.drawingBufferWidth/W;
  var softFrac = softs.filter(function(v){return v>0}).length/softs.length;

  return JSON.stringify({
    msInstalled: !!window.__msInstalled,
    msDbg: (window.__msDbg? {samples:window.__msDbg.samples, S:window.__msDbg.S,
             blits:(window.__msDbg.blits?window.__msDbg.blits():null),
             errs:(window.__msDbg.errs?window.__msDbg.errs():null),
             lastErr:(window.__msDbg.lastErr?window.__msDbg.lastErr():null)} : null),
    bufferSize:S, ctxIndex:ci, channel:CH,
    gridPx:[W,H], screen:[gl.drawingBufferWidth, gl.drawingBufferHeight],
    upscaleX:+up.toFixed(3), n:xs.length,
    stepMed:med, stepZeroFrac:+zero.toFixed(3),
    stepMedPx:+(med*up).toFixed(3),
    stepMode:hMode, stepModePx:+(hMode*up).toFixed(3),
    tramRise:runs[Math.floor(runs.length/2)],
    tramRisePx:+(runs[Math.floor(runs.length/2)]*up).toFixed(2),
    edgeSoftMed:ss[Math.floor(ss.length/2)], edgeSoftMax:ss[ss.length-1],
    edgeSoftRowFrac:+softFrac.toFixed(3),
    maxStepMed:ms[Math.floor(ms.length/2)],
    firstEdgeSpan: xs[xs.length-1]-xs[0]
  });
})()
"""


def ev(pg, expr, n=3, pause=2.0):
    for i in range(n):
        try:
            return pg.ev(expr)
        except Exception as e:  # noqa: BLE001
            print('    ev retry(%d): %s' % (i, str(e)[:60]))
            time.sleep(pause)
    return None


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


def show(tag, j):
    if j.get('stepMode') is None:
        print('  %-10s %s' % (tag, json.dumps(j, ensure_ascii=False)[:230]))
        return
    print('  %-10s ms=%-5s buf=%-5s grid=%-11s up=%-6s stepMode=%-2s(%spx) tram=%-3s(%spx) '
          'soft=%s/%s(rowFrac=%s) maxStep=%s'
          % (tag, j.get('msInstalled'), j['bufferSize'], '%dx%d' % tuple(j['gridPx']),
             j['upscaleX'], j['stepMode'], j['stepModePx'], j['tramRise'], j['tramRisePx'],
             j['edgeSoftMed'], j['edgeSoftMax'], j['edgeSoftRowFrac'], j['maxStepMed']))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ship', default='ougen_8')
    ap.add_argument('--win', default='1400,1000')
    ap.add_argument('--samples', type=int, default=4)
    ap.add_argument('--modes', default='off,on,off2',
                    help='off=基线(不注入), on=注入MSAA, off2=阴性对照(重载无注入)')
    a = ap.parse_args()
    win = tuple(int(v) for v in a.win.split(','))
    os.makedirs(OUT, exist_ok=True)

    res = {}
    order = [x.strip() for x in a.modes.split(',') if x.strip()]
    for mode in order:
        inject = mode.startswith('on')
        setbuf = None
        if mode.startswith('buf'):
            try:
                setbuf = int(mode.replace('buf', ''))
            except ValueError:
                setbuf = None
        print('\n=== %s (inject=%s samples=%s setbuf=%s) ===' % (mode, inject, a.samples, setbuf))
        try:
            pg = cdp_helper.open_page(BASE + '/index.html?ship=' + a.ship,
                                      win=win, tag='ms_' + mode)
        except Exception as e:  # noqa: BLE001
            print('  OPEN FAIL:', str(e)[:120])
            res[mode] = {'err': 'OPEN_FAIL'}
            continue
        try:
            if not wait_ready(pg):
                print('  NOT READY')
                res[mode] = {'err': 'NOT_READY'}
                continue
            time.sleep(2.0)
            ev(pg, PIN)
            time.sleep(1.5)
            if setbuf:
                print('  setbuf:', ev(pg, SETBUF % setbuf))
                time.sleep(3.0)
                ev(pg, PIN)
                time.sleep(1.5)
            if inject:
                print('  install:', ev(pg, INSTALL % a.samples))
                time.sleep(2.0)
                ev(pg, PIN)
                time.sleep(2.0)
            r = ev(pg, MEASURE, n=2, pause=3.0)
            try:
                j = json.loads(r) if r else {}
            except Exception:
                j = {'err': 'PARSE', 'raw': (r or '')[:200]}
            show(mode, j)
            if j.get('msDbg'):
                print('             msDbg:', json.dumps(j['msDbg'], ensure_ascii=False))
            res[mode] = j
        finally:
            try:
                pg.close()
            except Exception:
                pass

    p = os.path.join(OUT, 'msaa.json')
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print('\n写出:', p)

    print('\n===== 汇总（C 手段）=====')
    for k, v in res.items():
        if v.get('stepMode') is None:
            print('  %-8s %s' % (k, v.get('err') or '?'))
            continue
        print('  %-8s soft=%s/%s(rowFrac=%s) maxStep=%-3s stepMode=%spx tram=%spx'
              % (k, v['edgeSoftMed'], v['edgeSoftMax'], v['edgeSoftRowFrac'],
                 v['maxStepMed'], v['stepModePx'], v['tramRisePx']))
    return 0


if __name__ == '__main__':
    sys.exit(main())

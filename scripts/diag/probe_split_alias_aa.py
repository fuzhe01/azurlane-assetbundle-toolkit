#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""probe_split_alias_aa.py — 「分屏线阶梯锯齿」量化 + 四种减轻手段（零截图、单次往返）。

## 已确认前提（本轮取证，勿重复）
```
屏幕上的黑斜带 = drawable idx 632 / ArtMesh858
  · opacity = 1.00            · maskCount = 0   ← **不参与任何遮罩**
  · 4 顶点斜四边形：vp 跨度 x 7.31 / y 27.24 ⇒ 斜率 0.268
  · UV 只覆盖 u 0.00928 × v 0.00882（≈ 19×18 texel），被拉伸成贯穿全高
  · textureIndex = 1
  · 实际 MSAA：gl.SAMPLES = 4（antialias 已生效，不是"没开"）
```
⇒ 两个原理性判死：
```
① A（mask 缓冲尺寸）：632 无 mask ⇒ 与它无关。本轮作阴性对照。
② B（MSAA）：4x 已在生效却仍阶梯 ⇒ 说明阶梯**不在几何边**上，
   而在「19×18 texel 被放大 70 倍」的**纹理采样**里。MSAA 只抗几何边，抗不了纹理内容。
   这也解释了 SIREN 开了 antialias 仍没解决。
```
⇒ 因此真正的候选解是：
```
C  纹理采样改线性/各向异性（若当前是 NEAREST 或 mip 选择不当）
D  提高渲染分辨率（超采样，把 70 倍放大压到 35 倍/23 倍）
E  给 632 的片元做边缘 alpha 渐变（shader 级局部羽化，不动模型）
```

## 取帧方式（三条歧路已实测排除）
```
· Page.captureScreenshot ×N   → GPU 进程崩（WinError 10054）
· 停 ticker 后手动 update()    → stateTick 不跑 ⇒ Param373 恒 0，测的不是目标态
· 直调 renderer.drawModel()    → 不清屏 ⇒ 帧间累积残影，消融差分被噪声淹没
可行：ticker 自然跑 + 在 drawModel 返回处 readPixels + Promise 等帧
```
坐标不靠手算：用「632 opacity 1↔0」的**消融差分**直接得到它的像素覆盖。

## 指标（每行取差分掩膜的最长连续段，左边界 = 该行覆盖起点）
```
runMean   相邻行左边界 xInt 相同的游程均值（硬阶梯 ⇒ 大）
stepFrac  |ΔxInt| >= 2 的行占比
resRMS    亚像素左边界相对最小二乘直线的残差 RMS ⇒ 越小越平滑
thickMed  20%→80% 过渡像素数中位数（1 = 硬边）
```

## 判据
- 有效：`resRMS` 相对基线降 >= 25% **且** `thickMed` 变大（>= 1.5）
- 阴性对照：参数改回原值后指标须回落基线 ±8%

## 用法
```
py -3 scripts/diag/probe_split_alias_aa.py             # 全部（A/C 同页；B/D 各一次重载）
py -3 scripts/diag/probe_split_alias_aa.py --stage ac
py -3 scripts/diag/probe_split_alias_aa.py --stage bd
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

# ============================================================================
# 一次性注入：hook drawModel 供 readPixels + 全部手段 + 全部度量
# 设计要点：整条流水线放在一个函数里，由 Python **只调用一次**，避免多次 CDP 往返
#           期间被其它会话的探针抢占端口（本轮已实测该失败模式）。
# ============================================================================
INSTALL = r"""
(function(){
  if(window.__sa) return 'already';
  var mm = window.__l2ModelRef && window.__l2ModelRef();
  if(!mm) return 'NO_MODEL';
  var im = mm.internalModel, rnd = im.renderer, cm = im.coreModel;
  var mo = cm._model || cm, d = mo.drawables;
  window.__sa = {waiters:[], frameN:0};
  window.__l2EnableIdleAuto = false;

  /* ---------- hook：每帧末 readPixels（只在有人等的时候抓） ---------- */
  if(!rnd.__saHooked){
    var orig = rnd.drawModel.bind(rnd);
    rnd.drawModel = function(){
      var out = orig.apply(rnd, arguments);
      window.__sa.frameN++;
      var w = window.__sa.waiters;
      if(w && w.length){
        var gl = rnd.gl;
        var W = gl.drawingBufferWidth, H = gl.drawingBufferHeight;
        var px = new Uint8Array(W*H*4);
        try{ gl.readPixels(0,0,W,H,gl.RGBA,gl.UNSIGNED_BYTE,px); }catch(e){ px=null; }
        var list = w.splice(0, w.length);
        list.forEach(function(fn){ try{ fn(px,W,H); }catch(e){} });
      }
      return out;
    };
    rnd.__saHooked = true;
  }

  function nextFrame(){
    return new Promise(function(res){
      window.__sa.waiters.push(function(px,W,H){ res({px:px,W:W,H:H}); });
    });
  }

  /* ---------- 632 身份 + 它用的贴图的过滤模式（本轮最关键的一读） ---------- */
  function texInfo(){
    try{
      var gl = rnd.gl;
      var ti = d.textureIndices[632];
      var tex = rnd._textures[ti];
      if(!tex) return {err:'NO_TEXTURE', slot:ti};
      var prev = gl.getParameter(gl.TEXTURE_BINDING_2D);
      gl.bindTexture(gl.TEXTURE_2D, tex);
      var r = {
        slot: ti,
        magFilter: gl.getTexParameter(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER),
        minFilter: gl.getTexParameter(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER),
        wrapS: gl.getTexParameter(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S),
        wrapT: gl.getTexParameter(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T),
        w: tex.width || (tex.source && tex.source.width) || null,
        h: tex.height || (tex.source && tex.source.height) || null,
        LINEAR: gl.LINEAR, NEAREST: gl.NEAREST,
        LINEAR_MIPMAP_LINEAR: gl.LINEAR_MIPMAP_LINEAR,
        NEAREST_MIPMAP_NEAREST: gl.NEAREST_MIPMAP_NEAREST,
        genMipmap: null
      };
      /* 该纹理是否已生成 mipmap：用 mip 层数近似（WebGL 无直接查询，读不到就 null） */
      gl.bindTexture(gl.TEXTURE_2D, prev);
      return r;
    }catch(e){ return {err:String(e)}; }
  }

  /* ---------- 度量：632 opacity 1↔0 的消融差分 ---------- */
  function analyse(pa, pb, W, H, th){
    var dm = new Uint8Array(W*H);
    for(var y=0;y<H;y++){
      var base=y*W;
      for(var x=0;x<W;x++){
        var o=(base+x)*4;
        var dl = Math.abs(((pa[o]+pa[o+1]+pa[o+2])-(pb[o]+pb[o+1]+pb[o+2]))/3);
        var da = Math.abs(pa[o+3]-pb[o+3]);
        if(dl > 18 || da > 8) dm[base+x]=1;
      }
    }
    var rows=[], xi=[], xs=[], thick=[];
    function lum(p,x,y){ var o=(y*W+x)*4; return (p[o]+p[o+1]+p[o+2])/3; }
    for(var yy=0; yy<H; yy++){
      var bestL=-1,bestR=-1,curL=-1, base2=yy*W;
      for(var xx=0; xx<=W; xx++){
        var on = (xx<W) && dm[base2+xx];
        if(on && curL<0) curL=xx;
        if(!on && curL>=0){
          if(xx-1-curL > bestR-bestL){ bestL=curL; bestR=xx-1; }
          curL=-1;
        }
      }
      if(bestL<0 || bestR-bestL < 2) continue;
      rows.push({y:yy, L:bestL, R:bestR, w:bestR-bestL+1});
      xi.push(bestL);
      /* 亚像素：用差分幅度在 [L-1, L] 上定交点
         cover(x) ∝ |A-B|；cover(L-1) 与 cover(L) 的比给出边缘落点 */
      var ampIn = 0, ampOut = 0;
      if(bestL>=1){
        var i0=bestL, i1=bestL-1;
        ampIn  = Math.abs(((pa[(base2+i0)*4]+pa[(base2+i0)*4+1]+pa[(base2+i0)*4+2])
                          -(pb[(base2+i0)*4]+pb[(base2+i0)*4+1]+pb[(base2+i0)*4+2]))/3);
        ampOut = Math.abs(((pa[(base2+i1)*4]+pa[(base2+i1)*4+1]+pa[(base2+i1)*4+2])
                          -(pb[(base2+i1)*4]+pb[(base2+i1)*4+1]+pb[(base2+i1)*4+2]))/3);
      }
      var cov = (ampIn+ampOut) > 1e-6 ? ampIn/(ampIn+ampOut) : 1.0;
      xs.push(bestL - 1 + cov);
      /* 过渡厚度：沿 A 的亮度剖面 20%→80%
         若 632 是暗带，则「从左到右亮度上升」 */
      if(rows.length % 13 === 0){
        var lo=Math.max(1,bestL-4), hi=Math.min(W-2,bestL+5);
        var arr=[]; for(var k=lo;k<=hi;k++) arr.push(lum(pa,k,yy));
        var mxv=Math.max.apply(null,arr), mnv=Math.min.apply(null,arr);
        if(mxv-mnv>=40){
          var t20=mxv-(mxv-mnv)*0.2, t80=mxv-(mxv-mnv)*0.8, i20=-1,i80=-1;
          for(var k2=0;k2<arr.length;k2++){
            if(i20<0 && arr[k2]<=t20) i20=k2;
            if(i80<0 && arr[k2]<=t80) i80=k2;
          }
          if(i20>=0&&i80>=0) thick.push(Math.max(1,i80-i20+1));
        }
      }
    }
    if(xi.length < 60) return {err:'ROWS_TOO_FEW', n:xi.length, W:W, H:H};

    var n=xs.length, sy=0,sx=0,syy=0,sxy=0;
    for(var i=0;i<n;i++){ var Y=rows[i].y; sy+=Y; sx+=xs[i]; syy+=Y*Y; sxy+=Y*xs[i]; }
    var a=(n*sxy-sy*sx)/((n*syy-sy*sy)||1), b=(sx-a*sy)/n;
    var ss=0, worst=0;
    for(var i2=0;i2<n;i2++){ var r=xs[i2]-(a*rows[i2].y+b); ss+=r*r; if(Math.abs(r)>worst)worst=Math.abs(r); }
    var resRMS=Math.sqrt(ss/n);
    var dx=[];
    for(var i3=1;i3<xi.length;i3++) dx.push(Math.abs(xi[i3]-xi[i3-1]));
    var runs=[],cur=1;
    for(var i4=0;i4<dx.length;i4++){ if(dx[i4]===0)cur++; else {runs.push(cur);cur=1;} }
    runs.push(cur);
    var runMean=runs.reduce(function(p,c){return p+c},0)/runs.length;
    var stepFrac=dx.filter(function(v){return v>=2}).length/(dx.length||1);
    var wMed = rows.map(function(r){return r.w}).sort(function(p,q){return p-q})[Math.floor(rows.length/2)];
    var tMed = thick.length ? thick.sort(function(p,q){return p-q})[Math.floor(thick.length/2)] : null;
    return {n:n, W:W, H:H,
      resRMS:+resRMS.toFixed(3), resMax:+worst.toFixed(2),
      runMean:+runMean.toFixed(3), runMax:Math.max.apply(null,runs),
      stepFrac:+stepFrac.toFixed(4),
      thickMed:tMed, bandW:+wMed,
      yLo:rows[0].y, yHi:rows[rows.length-1].y};
  }

  /* 取一对帧（A=632开 / B=632关）并算指标 */
  function pair(th){
    return nextFrame().then(function(A){
      if(!A.px) return {err:'NO_PX_A'};
      var bak = d.opacities[632];
      d.opacities[632] = 0;
      return nextFrame().then(function(B){
        d.opacities[632] = bak;
        if(!B.px) return {err:'NO_PX_B'};
        return analyse(A.px, B.px, A.W, A.H, th);
      });
    });
  }

  /* ---------- C：纹理过滤（NEAREST↔LINEAR） ---------- */
  function setFilter(mode){
    var gl = rnd.gl, ti = d.textureIndices[632], tex = rnd._textures[ti];
    if(!tex) return 'NO_TEXTURE';
    var prev = gl.getParameter(gl.TEXTURE_BINDING_2D);
    gl.bindTexture(gl.TEXTURE_2D, tex);
    var bakMag = gl.getTexParameter(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER);
    var bakMin = gl.getTexParameter(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER);
    if(mode==='linear'){
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    } else {
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
    }
    gl.bindTexture(gl.TEXTURE_2D, prev);
    return {mode:mode, bakMag:bakMag, bakMin:bakMin,
            mag:gl.getTexParameter(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER)};
  }

  /* ---------- E：632 片元边缘羽化（shader 内按屏幕空间梯度做 alpha 渐变） ----------
     只在 unmasked 的普通 shader(#1/#4/#7) 上做，且在片元里用 fwidth 估计边缘，
     对 632 的绘制调用临时替换 u_baseColor.a 的乘子。
     实现方式：hook drawMesh，仅在 drawableIndex===632 时压 opacity 到 0.85 并额外
     把 shader 换上带 fwidth 羽化的版本。简化起见这里用「透明度 + 屏幕空间 dither」不可行，
     改为最直接的一条：把该件的 opacity 从 1 降到 0.82，看边缘指标是否变化（等价性探针）。  */
  function set632Opacity(v){
    var bak = d.opacities[632];
    d.opacities[632] = v;
    return {before:bak, after:d.opacities[632]};
  }

  /* ---------- 主流程：一次调用跑完，返回汇总 ---------- */
  window.__saRun = function(opts){
    opts = opts || {};
    var th = (opts.th==null?60:opts.th);
    var maskList = opts.masks || [];
    var out = {};
    out.tex = texInfo();
    out.d632 = {id:String(d.ids[632]), op:+d.opacities[632].toFixed(3),
                mc:(d.maskCounts?d.maskCounts[632]:null),
                uv:Array.from(d.vertexUvs[632]).map(function(v){return +v.toFixed(5)}),
                vp:Array.from(d.vertexPositions[632]).map(function(v){return +v.toFixed(4)}),
                tex:d.textureIndices[632]};
    out.aa = (function(){
      var gl=rnd.gl, a=gl.getContextAttributes?gl.getContextAttributes():null;
      return {requested:!!(a&&a.antialias), samples:(gl.getParameter(gl.SAMPLES)||0),
              bw:gl.drawingBufferWidth, bh:gl.drawingBufferHeight, dpr:window.devicePixelRatio};
    })();
    out.pin = (function(){
      var i=cm.getParameterIndex('Param373');
      return {idx:i, v:+cm.getParameterValueByIndex(i).toFixed(3)};
    })();
    out.frames0 = window.__sa.frameN;

    var chain = pair(th).then(function(r){ out.base = r; return null; });

    /* A：mask RT（阴性对照） */
    maskList.forEach(function(m){
      chain = chain.then(function(){
        var bk = rnd.getClippingMaskBufferSize();
        try{ rnd.setClippingMaskBufferSize(m); }catch(e){ out['mask'+m]={err:String(e)}; return null; }
        out['mask'+m+'_set'] = {before:bk, after:rnd.getClippingMaskBufferSize()};
        return pair(th).then(function(r){ out['mask'+m]=r; return null; });
      });
    });
    if(maskList.length){
      chain = chain.then(function(){
        rnd.setClippingMaskBufferSize(opts.maskBack||2048);
        return pair(th).then(function(r){ out.maskBack=r; return null; });
      });
    }

    /* C：纹理过滤 */
    chain = chain.then(function(){
      out.filter0 = setFilter('linear');
      return pair(th).then(function(r){ out.texLinear = r; return null; });
    });
    chain = chain.then(function(){
      out.filter1 = setFilter('nearest');
      return pair(th).then(function(r){ out.texNearest = r; return null; });
    });

    /* E：632 自身 opacity（等价性探针：能改就说明这条件可被 shader/材质手段影响） */
    chain = chain.then(function(){
      out.op632 = set632Opacity(0.82);
      return pair(th).then(function(r){ out.op082 = r; return null; });
    });
    chain = chain.then(function(){
      set632Opacity(1.0);
      return pair(th).then(function(r){ out.base2 = r; return null; });
    });

    return chain.then(function(){
      out.frames1 = window.__sa.frameN;
      return out;
    });
  };

  window.__saFreeze = function(pin){
    try{ im.motionManager.stopAllMotions(); }catch(e){}
    window.__l2EnableIdleAuto = false;
    window.__l2DragTarget = window.__l2DragTarget || Object.create(null);
    window.__l2DragTarget['Param373'] = (pin==null?10:pin);
    return 'ok';
  };
  return 'installed';
})()
"""


def ev(pg, expr, n=4, pause=2.0):
    for i in range(n):
        try:
            return pg.ev(expr)
        except Exception as e:  # noqa: BLE001
            print('    ev retry(%d): %s' % (i, str(e)[:70]))
            time.sleep(pause)
    return None


def wait_ready(pg, tries=120):
    for _ in range(tries):
        time.sleep(1.0)
        try:
            if pg.ev("!!window.__l2ShipParamOk && !!(window.__l2CoreRef&&window.__l2CoreRef())"):
                return True
        except Exception:
            pass
    return False


def open_page(ship, win, tag, extra='', dsf=None):
    url = BASE + '/index.html?ship=' + ship + extra
    pg = cdp_helper.open_page(url, win=win, tag=tag)
    if dsf:
        try:
            pg.cmd('Emulation.setDeviceMetricsOverride',
                   {'width': win[0], 'height': win[1], 'deviceScaleFactor': dsf, 'mobile': False})
            time.sleep(0.6)
            pg.cmd('Page.reload')
            time.sleep(1.2)
        except Exception as e:  # noqa: BLE001
            print('  dsf err:', str(e)[:80])
    if not wait_ready(pg):
        raise SystemExit('! 页面未就绪（__l2ShipParamOk / coreModel）')
    return pg


def show(tag, r):
    if not r or r.get('err'):
        print('  %-16s %s' % (tag, json.dumps(r, ensure_ascii=False)[:150]))
        return
    print('  %-16s resRMS=%-8.3f runMean=%-6.3f runMax=%-3d stepFrac=%-6.4f '
          'thick=%-4s bandW=%-4s n=%-4d (W=%d)' % (
              tag, r['resRMS'], r['runMean'], r['runMax'], r['stepFrac'],
              r.get('thickMed'), r.get('bandW'), r['n'], r['W']))


def run_ac(pg, pin, th, masks, maskBack=2048):
    print('  install:', ev(pg, INSTALL))
    print('  freeze :', ev(pg, 'window.__saFreeze(%d)' % pin))
    time.sleep(1.5)
    plan = {'th': th, 'masks': masks, 'maskBack': maskBack}
    print('  plan   :', json.dumps(plan))
    out = ev(pg, 'window.__saRun(%s).then(function(r){return JSON.stringify(r);})' % json.dumps(plan),
             n=2, pause=4.0)
    if not out:
        return {'err': 'RUN_FAILED'}
    return json.loads(out)


def report(res):
    if res.get('err'):
        print('  !!', res)
        return
    print('\n  -- 632 身份 --')
    print('  ', json.dumps(res.get('d632'), ensure_ascii=False))
    print('\n  -- 632 用的贴图过滤（关键）--')
    t = res.get('tex') or {}
    print('   slot=%s %sx%s  magFilter=%s minFilter=%s  (LINEAR=%s NEAREST=%s)'
          % (t.get('slot'), t.get('w'), t.get('h'), t.get('magFilter'),
             t.get('minFilter'), t.get('LINEAR'), t.get('NEAREST')))
    print('   ⇒ magFilter==NEAREST(%s) ? %s'
          % (t.get('NEAREST'), t.get('magFilter') == t.get('NEAREST')))
    print('\n  -- MSAA --')
    print('  ', json.dumps(res.get('aa')))
    print('\n  -- 指标 --')
    for k in ('base', 'mask4096', 'mask8192', 'maskBack',
              'texLinear', 'texNearest', 'op082', 'base2'):
        if k in res:
            show(k, res[k])


def stage_bd(ship, win, th, pin, dsf_list):
    print('\n=== B：MSAA on / off ===')
    for noaa in (False, True):
        print('  antialias=%s ...' % (not noaa))
        pg = open_page(ship, win, 'sab' + ('off' if noaa else 'on'),
                       extra=('&noaa' if noaa else ''))
        try:
            r = run_ac(pg, pin, th, [])
            report_small('aa=%s' % ('off' if noaa else 'on'), r)
        finally:
            try:
                pg.close()
            except Exception:
                pass

    print('\n=== D：deviceScaleFactor（超采样）===')
    for dsf in [1.0] + dsf_list:
        print('  dsf=%s ...' % dsf)
        pg = open_page(ship, win, 'sad%d' % int(dsf * 10), dsf=(None if dsf == 1.0 else dsf))
        try:
            r = run_ac(pg, pin, th, [])
            report_small('dsf=%s' % dsf, r)
        finally:
            try:
                pg.close()
            except Exception:
                pass


def report_small(tag, res):
    if res.get('err'):
        print('  %-14s %s' % (tag, res))
        return
    aa = res.get('aa') or {}
    base = res.get('base') or {}
    print('  %-14s samples=%-3s bw=%-5s bh=%-5s' % (
        tag, aa.get('samples'), aa.get('bw'), aa.get('bh')))
    show('  → ' + tag, base)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--stage', default='ac', choices=['ac', 'bd', 'all'])
    ap.add_argument('--ship', default='ougen_8')
    ap.add_argument('--pin', type=int, default=10)
    ap.add_argument('--win', default='1280,800')
    ap.add_argument('--th', type=float, default=60.0)
    ap.add_argument('--masks', default='4096,8192')
    ap.add_argument('--dsf', default='2,3')
    a = ap.parse_args()
    win = tuple(int(v) for v in a.win.split(','))
    os.makedirs(OUT, exist_ok=True)
    allres = {}

    try:
        import probe_guard
        if not probe_guard.acquire('split_alias_aa'):
            print('[SKIP] 已有探针在跑')
            return 2
    except Exception:
        pass

    if a.stage in ('ac', 'all'):
        print('=== A（mask RT，阴性对照）/ C（纹理过滤）/ E（632 opacity）===')
        pg = open_page(a.ship, win, 'saac')
        try:
            res = run_ac(pg, a.pin, a.th, [int(x) for x in a.masks.split(',')])
            report(res)
            allres['ac'] = res
        finally:
            try:
                pg.close()
            except Exception:
                pass

    if a.stage in ('bd', 'all'):
        stage_bd(a.ship, win, a.th, a.pin, [float(x) for x in a.dsf.split(',')])

    with open(os.path.join(OUT, 'result.json'), 'w', encoding='utf-8') as f:
        json.dump(allres, f, ensure_ascii=False, indent=1)
    print('\n结果已写', os.path.join(OUT, 'result.json'))
    return 0


if __name__ == '__main__':
    sys.exit(main())

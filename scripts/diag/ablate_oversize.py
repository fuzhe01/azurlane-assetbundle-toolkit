"""ablate_oversize.py — 对「超界件」做消融：证明它就是画面上的那块异物。

## 判据（G3 消融，必须成对）
```
阳性：隐藏超界件 + 播触发动作  ⇒ 画面必须显著变化（在它覆盖的区域）
阴性：隐藏一个普通大件 + 同动作 ⇒ 变化必须明显更小（或为 0）
```
只有「阳性大、阴性小」同时成立，才能说「这块异物是它画的」。
（§47：阴性对照的指标必须落在被测对象所在区域）

## 用法
```
py -3 scripts/diag/ablate_oversize.py --ship feiteliekaer_4 --clip touch_drag50 --idx 1121,1123
py -3 scripts/diag/ablate_oversize.py --ship feiteliekaer_4 --clip touch_drag50 --auto
```
`--auto` 会自动挑「面积占比 > 300% 的件」当阳性、「面积 10~60% 的普通件」当阴性。
"""

"""⚠️ 判据不可用（2026-11-18 反证）—— 仅留档，勿直接当判据用。

判据失效原因：只测 over[:4]，漏掉真正的大件；且用单次测量，噪声极差 85%
详见 docs/DIAG_feiteliekaer_4_ghost_20261118.md 的「已否证假设」表。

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

DUMP = r"""(()=>{try{
  const cm=window.__l2ModelRef().internalModel.coreModel; const n=cm.getDrawableCount();
  let cw=0,ch=0; try{ cw=cm.getCanvasWidth(); ch=cm.getCanvasHeight(); }catch(e){}
  const out=[]; let ux0=1e9,uy0=1e9,ux1=-1e9,uy1=-1e9;
  for(let i=0;i<n;i++){
    let v=null; try{ v=cm.getDrawableVertexPositions(i); }catch(e){}
    if(!v||v.length<8) continue;
    let x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;
    for(let k=0;k<v.length;k+=2){ const x=v[k],y=v[k+1];
      if(!isFinite(x)||!isFinite(y)) continue;
      if(x<x0)x0=x; if(x>x1)x1=x; if(y<y0)y0=y; if(y>y1)y1=y; }
    if(!(x1>x0&&y1>y0)) continue;
    if(x0<ux0)ux0=x0; if(x1>ux1)ux1=x1; if(y0<uy0)uy0=y0; if(y1>uy1)uy1=y1;
    let op=0,vis=false,blend=0;
    try{ op=cm.getDrawableOpacity(i); }catch(e){}
    try{ vis=!!cm.getDrawableDynamicFlagIsVisible(i); }catch(e){}
    try{ blend=cm.getDrawableBlendMode(i); }catch(e){}
    out.push([i,+(x1-x0).toFixed(2),+(y1-y0).toFixed(2),+op.toFixed(4),vis?1:0,blend]);
  }
  if(!(cw>0&&ch>0)){ cw=ux1-ux0; ch=uy1-uy0; }
  return JSON.stringify({c:[+cw.toFixed(2),+ch.toFixed(2)],d:out});
}catch(e){return JSON.stringify({err:String(e)})}})()"""

RECT_JS = r"""(()=>{try{
  const cv=document.querySelector('#l2wrap canvas')||document.querySelector('canvas');
  if(!cv) return JSON.stringify({err:'no-canvas'});
  const r=cv.getBoundingClientRect();
  return JSON.stringify({x:r.left,y:r.top,w:r.width,h:r.height});
}catch(e){return JSON.stringify({err:String(e)})}})()"""

SETOP = r"""(()=>{try{
  const cm=window.__l2ModelRef().internalModel.coreModel;
  var m=cm._model||cm, dr=m.drawables;
  var ids=(%s), vals=(%s);
  for(var k=0;k<ids.length;k++){ try{ dr.opacities[ids[k]]=vals[k]; }catch(e){} }
  try{ if(window.PIXI&&PIXI.Ticker) PIXI.Ticker.shared.update(window.__zT0||performance.now()); }catch(e){}
  return 'ok';
}catch(e){return 'err:'+e}})()"""


def wait_ready(pg):
    for _ in range(60):
        time.sleep(0.8)
        if pg.ev("(function(){try{return (typeof window.GALLERY==='object'&&typeof window.__l2CoreRef==='function'&&window.__l2CoreRef())?'y':'n';}catch(e){return 'n'}})()") == 'y':
            time.sleep(2.5)
            return True
    return False


def zone(pg, path):
    from PIL import Image
    rect = json.loads(pg.ev(RECT_JS))
    if not rect or rect.get('err'):
        return {}
    pg.shot(path)
    im = Image.open(path).convert('RGB')
    W, H = im.size
    x0, y0 = int(max(0, rect['x'])), int(max(0, rect['y']))
    x1, y1 = int(min(W, rect['x'] + rect['w'])), int(min(H, rect['y'] + rect['h']))
    if x1 <= x0 or y1 <= y0:
        return {}
    cells = []
    for gy in range(3):
        for gx in range(3):
            a = x0 + (x1 - x0) * gx // 3; b = x0 + (x1 - x0) * (gx + 1) // 3
            c = y0 + (y1 - y0) * gy // 3; d = y0 + (y1 - y0) * (gy + 1) // 3
            if b <= a or d <= c:
                cells.append([0, 0, 0]); continue
            cells.append(list(im.crop((a, c, b, d)).resize((1, 1), Image.BOX).getpixel((0, 0))))
    return {'cells': cells, 'path': path}


def maxdiff(a, b):
    if not a.get('cells') or not b.get('cells'):
        return -1
    m = 0
    for x, y in zip(a['cells'], b['cells']):
        m = max(m, max(abs(x[i] - y[i]) for i in range(3)))
    return m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ship', default='feiteliekaer_4')
    ap.add_argument('--clip', default='touch_drag50')
    ap.add_argument('--idx', default=None, help='阳性候选，逗号分隔；缺省配合 --auto')
    ap.add_argument('--auto', action='store_true')
    ap.add_argument('--settle', type=float, default=2.0)
    a = ap.parse_args()

    pg = cdp_helper.open_page(BASE + '/index.html?ship=' + a.ship, win=(1400, 1000), tag='ab')
    try:
        if not wait_ready(pg):
            print('❌ 页面未就绪')
            return 1

        # 播触发动作
        pg.ev("(function(){try{return String(window.__l2play&&window.__l2play(%s));}catch(e){return 'e'}})()" % json.dumps(a.clip))
        time.sleep(a.settle)
        snap = json.loads(pg.ev(DUMP))
        cw, ch = snap['c']
        tot = float(cw) * float(ch)
        info = {}
        for i, w, h, op, vis, blend in snap['d']:
            info[i] = dict(frac=(w * h) / tot if tot else 0, op=op, vis=bool(vis), blend=blend, wh=(w, h))

        over = [i for i, v in info.items() if v['frac'] > 3.0 and v['vis'] and v['op'] > 0.02]
        normal = [i for i, v in info.items() if 0.10 < v['frac'] < 0.60 and v['vis'] and v['op'] > 0.05]
        print('画布 %.2f x %.2f' % (cw, ch))
        print('超界件（面积>300%%）: %s' % (over[:10] or '无'))
        for i in over[:10]:
            v = info[i]
            print('    idx=%-5d 面积 %8.0f%% op=%.3f blend=%d wh=%.0fx%.0f' % (
                i, v['frac'] * 100, v['op'], v['blend'], v['wh'][0], v['wh'][1]))

        if a.idx:
            pos = [int(x) for x in a.idx.split(',') if x.strip().isdigit()]
        else:
            pos = over[:4]
        neg = normal[:1]
        if not pos:
            print('无超界件 ⇒ 该动作下不存在「巨型件」这条假设')
            return 1

        # 冻结帧后消融
        pg.ev("(function(){try{if(!window.PIXI||!PIXI.Ticker)return 'no-pixi';PIXI.Ticker.shared.stop();window.__zT0=performance.now();return 'stopped';}catch(e){return 'e'}})()")
        time.sleep(0.4)
        base = zone(pg, os.path.join(ROOT, '.diag', 'ab_over_base.png'))
        print('基线 cells=%s' % (base.get('cells'),))

        print()
        print('--- 阳性（超界件）---')
        pos_res = []
        for i in pos:
            cur = pg.ev("(function(){try{var m=window.__l2ModelRef().internalModel.coreModel;var d=(m._model||m).drawables;return String(d.opacities[%d]);}catch(e){return 'ERR'}})()" % i)
            pg.ev(SETOP % ('[%d]' % i, '[0]'))
            time.sleep(0.35)
            z = zone(pg, os.path.join(ROOT, '.diag', 'ab_over_h%d.png' % i))
            d = maxdiff(base, z)
            pg.ev(SETOP % ('[%d]' % i, '[%s]' % (cur if cur not in ('ERR', 'undefined', 'null') else '1')))
            time.sleep(0.2)
            pos_res.append((i, d))
            print('    idx=%-5d 隐藏后差=%d' % (i, d))

        print('--- 阴性（普通大件）---')
        neg_res = []
        for i in neg:
            cur = pg.ev("(function(){try{var m=window.__l2ModelRef().internalModel.coreModel;var d=(m._model||m).drawables;return String(d.opacities[%d]);}catch(e){return 'ERR'}})()" % i)
            pg.ev(SETOP % ('[%d]' % i, '[0]'))
            time.sleep(0.35)
            z = zone(pg, os.path.join(ROOT, '.diag', 'ab_over_n%d.png' % i))
            d = maxdiff(base, z)
            pg.ev(SETOP % ('[%d]' % i, '[%s]' % (cur if cur not in ('ERR', 'undefined', 'null') else '1')))
            time.sleep(0.2)
            neg_res.append((i, d))
            print('    idx=%-5d 隐藏后差=%d' % (i, d))

        pmax = max((d for _, d in pos_res), default=0)
        nmax = max((d for _, d in neg_res), default=-1)
        print()
        if pmax > 20 and pmax > nmax:
            print('✅ 结论成立：超界件就是画面异物（阳性差 %d >> 阴性差 %d）' % (pmax, nmax))
        elif pmax <= 6:
            print('❌ 超界件对画面无可见影响（阳性差 %d）⇒ 残影不是它' % pmax)
        else:
            print('⚠️ 区分力不足：阳性 %d / 阴性 %d' % (pmax, nmax))
        return 0
    finally:
        try:
            pg.close()
        except Exception:
            pass


if __name__ == '__main__':
    sys.exit(main())

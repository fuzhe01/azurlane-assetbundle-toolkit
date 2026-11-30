#!/usr/bin/env python3
"""标定：顶点空间 → 屏幕的**可信仿射映射**，以及它与像素实测的对照。

问三件事：
 1. `mdl.getLocalBounds()` / `im.width,im.height` / `ppu` 各是什么口径
 2. 用「顶点总包围盒 → 模型本地包围盒」推出的仿射，预测分屏线屏幕 x 是多少
 3. 该预测与像素差分实测的「被揭开区间」是否吻合

只读。输出 .diag/split_ougen_affine.json
"""
import json
import os
import sys
import time

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.stdout.reconfigure(encoding='utf-8')
import cdp_helper  # noqa: E402
from PIL import Image, ImageChops  # noqa: E402

URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=ougen_8'
D = os.path.join(ROOT, '.diag')

JS = r"""(()=>{try{
  const m=window.__l2ModelRef(); const im=m.internalModel; const c=im.coreModel;
  const n=c.getDrawableCount();
  let x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;
  for(let i=0;i<n;i++){
    let p=null; try{ p=c.getDrawableVertexPositions(i); }catch(e){ continue; }
    if(!p||p.length<4) continue;
    for(let k=0;k+1<p.length;k+=2){
      if(p[k]<x0)x0=p[k]; if(p[k]>x1)x1=p[k];
      if(p[k+1]<y0)y0=p[k+1]; if(p[k+1]>y1)y1=p[k+1]; } }
  const lb=m.getLocalBounds();
  const id=633;
  const snap=(v)=>{ c.setParameterValueById('Param373',v); c.update();
     const p=c.getDrawableVertexPositions(id);
     const vs=[]; for(let k=0;k+1<p.length;k+=2) vs.push([p[k],p[k+1]]); return vs; };
  const save=+c.getParameterValueByIndex(c.getParameterIndex('Param373'));
  const V0=snap(0), V20=snap(20);
  c.setParameterValueById('Param373',save); c.update();
  return JSON.stringify({
    vbox:{x0:x0,y0:y0,x1:x1,y1:y1},
    localBounds:{x:lb.x,y:lb.y,w:lb.width,h:lb.height},
    imW:im.width, imH:im.height, ppu:im.pixelsPerUnit,
    mdl:{x:m.x,y:m.y,sx:m.scale.x,sy:m.scale.y,w:m.width,h:m.height},
    V0:V0.map(v=>[+v[0].toFixed(2),+v[1].toFixed(2)]),
    V20:V20.map(v=>[+v[0].toFixed(2),+v[1].toFixed(2)])
  });
}catch(e){return JSON.stringify({err:String(e),stack:String(e.stack||'')})}})()"""

SETP = """(()=>{try{ const c=window.__l2ModelRef().internalModel.coreModel;
  c.setParameterValueById('Param373', %s); c.update();
  return 'ok'; }catch(e){return 'ERR '+e}})()"""


def open_ok(tag):
    pg = None
    for attempt in range(4):
        try:
            pg = cdp_helper.open_page(URL, win=(1400, 1000), tag=tag + str(attempt))
            t0 = time.time()
            while time.time() - t0 < 45:
                if pg.ev("String(window.__l2ShipParamOk===true)") == 'true':
                    time.sleep(2.5)
                    return pg
                time.sleep(0.5)
            raise RuntimeError('模型未就位')
        except Exception as e:  # noqa: BLE001
            print('  开页尝试 %d 失败: %s' % (attempt + 1, str(e)[:110]))
            time.sleep(2.5)
    raise RuntimeError('开页失败')


def main():
    pg = open_ok('splaff')
    d = json.loads(pg.ev(JS))
    print(json.dumps(d, ensure_ascii=False))

    # 像素实测：0 vs 20 的「被揭开区间」端点（逐行）
    shots = {}
    for v in (0, 20):
        pg.ev(SETP % v)
        time.sleep(0.55)
        f = os.path.join(D, 'split_aff_%02d.png' % v)
        pg.shot(f)
        shots[v] = f
    a = Image.open(shots[0]).convert('RGB')
    b = Image.open(shots[20]).convert('RGB')
    diff = ImageChops.difference(a, b).convert('L')
    px = diff.load()
    W, H = diff.size
    rows = {}
    for y in (100, 150, 200, 250, 300, 350, 400, 450, 500):
        xs = [x for x in range(W) if px[x, y] > 16]
        rows[y] = [xs[0], xs[-1], len(xs)] if xs else None
    print('像素差分行区间 [min,max,n]:', json.dumps(rows))

    # 用「顶点包围盒 → 本地包围盒」推仿射，预测两条竖边（param0 / param20 的左边界两顶点）
    vb, lb = d['vbox'], d['localBounds']
    kx = lb['w'] / (vb['x1'] - vb['x0'])
    ky = lb['h'] / (vb['y1'] - vb['y0'])

    def toLocal(vx, vy):
        return (lb['x'] + (vx - vb['x0']) * kx,
                lb['y'] + (vb['y1'] - vy) * ky)

    mdl = d['mdl']
    def toGlobal(vx, vy):
        lx, ly = toLocal(vx, vy)
        return (mdl['x'] + lx * mdl['sx'], mdl['y'] + ly * mdl['sy'])

    pred = {}
    for tag in ('V0', 'V20'):
        pred[tag] = [[round(v[0], 2), round(v[1], 2)] + [round(z, 1) for z in toGlobal(v[0], v[1])]
                     for v in d[tag]]
    print('仿射预测（顶点 → 屏幕）:')
    for tag, rows2 in pred.items():
        print(' ', tag)
        for r in rows2:
            print('    V(%.2f,%.2f) -> S(%.1f,%.1f)' % tuple(r))

    out = {'page': d, 'pixelRows': rows, 'affine': {'kx': kx, 'ky': ky},
           'pred': pred}
    p = os.path.join(D, 'split_ougen_affine.json')
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    pg.ev(SETP % 0)
    print('写出:', p)


if __name__ == '__main__':
    main()

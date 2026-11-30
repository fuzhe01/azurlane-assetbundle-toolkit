#!/usr/bin/env python3
"""决定性验证：顶点坐标单位 = 画布像素（原点在 canvasinfo.CanvasOrigin）。

假设 H：local_px = (vx + CanvasOriginX, CanvasOriginY - vy)，屏幕 = mdl.toGlobal(local_px)。
零假设 Z：顶点单位是 V（即 local_px = (vx+cux/2)*ppu）—— 页面现用口径。

判据（载荷）：把 Param373 设 0/10/20，用两条换算各预测「遮罩左边界的屏幕 x」，
再与**像素差分实测**的「被揭开区间的左端」对账。哪条路径的系统偏差小就是对的。

只读。输出 .diag/split_ougen_hypo.json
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
  const md=c._model||{}; const ci=md.canvasinfo||{};
  const ppu=im.pixelsPerUnit;
  const cux=im.width/ppu, cuy=im.height/ppu, s=m.scale.x;
  const id=633;
  const snap=(v)=>{ c.setParameterValueById('Param373',v); c.update();
    const p=c.getDrawableVertexPositions(id); const o=[];
    for(let k=0;k+1<p.length;k+=2) o.push([p[k],p[k+1]]); return o; };
  const save=+c.getParameterValueByIndex(c.getParameterIndex('Param373'));
  const out={ ci:ci, ppu:ppu, cux:cux, cuy:cuy,
              mdl:{x:m.x,y:m.y,sx:m.scale.x,sy:m.scale.y,w:m.width,h:m.height}, pts:{} };
  for(const v of [0,10,20]){
    const V=snap(v);
    // 左边界两点（x 最小）
    const ord=V.map((q,i)=>[q[0],i]).sort((a,b)=>a[0]-b[0]).slice(0,2).map(z=>z[1]);
    out.pts[v]={
      all: V.map(q=>[+q[0].toFixed(2), +q[1].toFixed(2)]),
      left: ord.map(i=>({vx:+V[i][0].toFixed(2), vy:+V[i][1].toFixed(2),
        // H：像素口径
        Hx:+(m.toGlobal(new PIXI.Point(V[i][0]+(ci.CanvasOriginX||0),
                                       (ci.CanvasOriginY||0)-V[i][1])).x).toFixed(1),
        Hy:+(m.toGlobal(new PIXI.Point(V[i][0]+(ci.CanvasOriginX||0),
                                       (ci.CanvasOriginY||0)-V[i][1])).y).toFixed(1),
        // Z：V 口径（页面现用）
        Zx:+(m.x+(V[i][0]+cux/2)*ppu*s).toFixed(1),
        Zy:+(m.y+(cuy/2-V[i][1])*ppu*s).toFixed(1)}))
    };
  }
  c.setParameterValueById('Param373',save); c.update();
  return JSON.stringify(out);
}catch(e){return JSON.stringify({err:String(e),stack:String(e.stack||'')})}})()"""

SETP = """(()=>{try{ const c=window.__l2ModelRef().internalModel.coreModel;
  c.setParameterValueById('Param373', %s); c.update(); return 'ok'; }catch(e){return 'ERR '+e}})()"""


def open_ok(tag):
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
    pg = open_ok('splhypo')
    d = json.loads(pg.ev(JS))
    print('canvasinfo', d['ci'])
    print('mdl', d['mdl'], 'cux', round(d['cux'], 2), 'cuy', round(d['cuy'], 2))
    for v in ('0', '10', '20'):
        print('v=%s' % v)
        for p in d['pts'][v]['left']:
            print('   V(%.2f,%.2f)  H->S(%.0f,%.0f)   Z->S(%.0f,%.0f)'
                  % (p['vx'], p['vy'], p['Hx'], p['Hy'], p['Zx'], p['Zy']))

    # 像素：0 vs 20 的差分左端
    shots = {}
    for v in (0, 20):
        pg.ev(SETP % v)
        time.sleep(0.55)
        f = os.path.join(D, 'split_hypo_%02d.png' % v)
        pg.shot(f)
        shots[v] = Image.open(f).convert('RGB')
    diff = ImageChops.difference(shots[0], shots[20]).convert('L')
    px = diff.load()
    W, H = diff.size
    print('\n像素差分（0 vs 20）逐行左端 x:')
    meas = {}
    for y in (150, 250, 350, 450, 550, 650):
        xs = [x for x in range(W) if px[x, y] > 14]
        meas[y] = [xs[0], xs[-1], len(xs)] if xs else None
        print('   y=%-4d %s' % (y, meas[y]))

    out = {'page': d, 'pixelRows': meas}
    p = os.path.join(D, 'split_ougen_hypo.json')
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    pg.ev(SETP % 0)
    print('写出:', p)


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""口径 A/B 判定：把「顶点 → 屏幕」的两种换算式与**像素实测的竖直边**对照。

三种换算（mdl 为 PIXI 模型节点，s=scale，ppu=280，cux/cuy 为画布 V 尺寸）：
  A 现状公式   x = mdl.x + (vx + cux/2)*ppu*s      ← 当前 splitScreenX
  B 左下原点   x = mdl.x +  vx       *ppu*s
  C 中心原点   x = mdl.x +  vx       *ppu*s        （同 B 的 x；y 用 cuy/2-vy）

像素判据：在 x∈[320,1250] 内逐行找最强竖直边（分屏线是硬边），
取 v=0 与 v=20 两帧，看哪一路换算式能同时对上。

只读。输出 .diag/split_ougen_ab.json
"""
import json
import os
import sys
import time

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.stdout.reconfigure(encoding='utf-8')
import cdp_helper  # noqa: E402
from PIL import Image  # noqa: E402

URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=ougen_8'
D = os.path.join(ROOT, '.diag')

JS = r"""(()=>{try{
  const m=window.__l2ModelRef(); const im=m.internalModel; const c=im.coreModel;
  const ppu=im.pixelsPerUnit, cux=im.width/ppu, cuy=im.height/ppu, s=m.scale.x;
  const id=633;
  const snap=(v)=>{ c.setParameterValueById('Param373',v); c.update();
    const p=c.getDrawableVertexPositions(id); const o=[];
    for(let k=0;k+1<p.length;k+=2) o.push([p[k],p[k+1]]); return o; };
  const save=+c.getParameterValueByIndex(c.getParameterIndex('Param373'));
  const V0=snap(0), V20=snap(20);
  c.setParameterValueById('Param373',save); c.update();
  const r=document.querySelector('canvas').getBoundingClientRect();
  const pred=(V, cy, mode)=>{
    const Vy = (mode==='A'||mode==='Bleft') ? null : null;
    // 左边界两点：x 最小两点
    const ord=V.map((q,i)=>[q[0],i]).sort((a,b)=>a[0]-b[0]).slice(0,2).map(z=>z[1]);
    const pts=ord.map(i=>({x:V[i][0], y:V[i][1]}));
    // 目标屏幕 y → 顶点 y（用左下原点：py=(cuy-vy)*ppu*s + mdl.y + r.top）
    const vy = cuy - ((cy - r.top) - m.y)/(ppu*s);
    const [p0,p1]=pts; const dy=p1.y-p0.y;
    const k=Math.abs(dy)<1e-9?0:(vy-p0.y)/dy;
    const vx = p0.x + (p1.x-p0.x)*Math.max(0,Math.min(1,k));
    return { vx:+vx.toFixed(3), vy:+vy.toFixed(3),
             A: +(r.left + m.x + (vx + cux/2)*ppu*s).toFixed(1),
             B: +(r.left + m.x +  vx        *ppu*s).toFixed(1) };
  };
  return JSON.stringify({ ppu:ppu, cux:+cux.toFixed(3), cuy:+cuy.toFixed(3), s:+s.toFixed(5),
    mdl:{x:+m.x.toFixed(2), y:+m.y.toFixed(2), w:+m.width.toFixed(1), h:+m.height.toFixed(1)},
    canvas:{l:r.left,t:r.top,w:r.width,h:r.height},
    V0:V0.map(v=>[+v[0].toFixed(2),+v[1].toFixed(2)]),
    V20:V20.map(v=>[+v[0].toFixed(2),+v[1].toFixed(2)]),
    __snap__:1 });
}catch(e){return JSON.stringify({err:String(e),stack:String(e.stack||'')})}})()"""

PRED = r"""(()=>{try{
  const m=window.__l2ModelRef(); const im=m.internalModel; const c=im.coreModel;
  const ppu=im.pixelsPerUnit, cux=im.width/ppu, cuy=im.height/ppu, s=m.scale.x;
  const r=document.querySelector('canvas').getBoundingClientRect();
  const id=633;
  const snap=(v)=>{ c.setParameterValueById('Param373',v); c.update();
    const p=c.getDrawableVertexPositions(id); const o=[];
    for(let k=0;k+1<p.length;k+=2) o.push([p[k],p[k+1]]); return o; };
  const save=+c.getParameterValueByIndex(c.getParameterIndex('Param373'));
  const A=snap(0), B=snap(20); c.setParameterValueById('Param373',save); c.update();
  const calc=(V,cy)=>{
    const ord=V.map((q,i)=>[q[0],i]).sort((a,b)=>a[0]-b[0]).slice(0,2).map(z=>z[1]);
    const pts=ord.map(i=>({x:V[i][0], y:V[i][1]}));
    const vy = cuy - ((cy - r.top) - m.y)/(ppu*s);
    const [p0,p1]=pts; const dy=p1.y-p0.y;
    const k=Math.abs(dy)<1e-9?0:(vy-p0.y)/dy;
    const vx = p0.x + (p1.x-p0.x)*Math.max(0,Math.min(1,k));
    return { vx:vx, vy:vy,
             A:+(r.left+m.x+(vx+cux/2)*ppu*s).toFixed(1),
             B:+(r.left+m.x+vx*ppu*s).toFixed(1) };
  };
  const out={};
  for(const cy of [__CYS__]){ out[cy]={ v0:calc(A,cy), v20:calc(B,cy) }; }
  return JSON.stringify(out);
}catch(e){return JSON.stringify({err:String(e),stack:String(e.stack||'')})}})()"""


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


def strong_edge(im, y, xlo, xhi, w=3):
    g = im.convert('L')
    px = g.load()
    W, H = g.size
    sc = []
    for x in range(max(w, xlo), min(W - w, xhi)):
        s = abs(px[x + w, y] - px[x - w, y]) + abs(px[x + w, y + 1] - px[x - w, y + 1])
        sc.append((s, x))
    sc.sort(reverse=True)
    return sc[:4]


def main():
    pg = open_ok('splitab')
    base = json.loads(pg.ev(JS))
    print('mdl', base['mdl'], 'canvas', base['canvas'])
    print('V0', base['V0'], 'V20', base['V20'])

    shots = {}
    for v in (0, 20):
        pg.ev("(()=>{try{const c=window.__l2ModelRef().internalModel.coreModel;"
              "c.setParameterValueById('Param373',%d);c.update();return 'ok'}catch(e){return 'ERR'}})()" % v)
        time.sleep(0.55)
        f = os.path.join(D, 'split_ab_%02d.png' % v)
        pg.shot(f)
        shots[v] = Image.open(f)

    cys = [110, 200, 300, 400, 500]
    pred = json.loads(pg.ev(PRED.replace('__CYS__', ','.join(str(c) for c in cys))))
    print('\n换算预测（A=现状公式 / B=左下原点）:')
    for cy in cys:
        r = pred[str(cy)]
        print('  cy=%-4d v0: vx=%.2f A=%.0f B=%.0f | v20: vx=%.2f A=%.0f B=%.0f'
              % (cy, r['v0']['vx'], r['v0']['A'], r['v0']['B'],
                 r['v20']['vx'], r['v20']['A'], r['v20']['B']))

    print('\n像素实测最强竖直边（x 320..1250）:')
    meas = {}
    for cy in cys:
        e0 = strong_edge(shots[0], cy, 320, 1250)
        e20 = strong_edge(shots[20], cy, 320, 1250)
        meas[cy] = {'v0': e0, 'v20': e20}
        print('  cy=%-4d v0: %s' % (cy, [(s, x) for s, x in e0]))
        print('           v20: %s' % ([(s, x) for s, x in e20],))

    out = {'base': base, 'pred': pred, 'meas': meas}
    p = os.path.join(D, 'split_ougen_ab.json')
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    pg.ev("(()=>{try{const c=window.__l2ModelRef().internalModel.coreModel;"
          "c.setParameterValueById('Param373',0);c.update();return 'ok'}catch(e){return 'ERR'}})()")
    print('写出:', p)


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""ougen_8 分屏线屏幕坐标对账：页面公式 vs PIXI toGlobal（含父容器变换）。

只读。输出 .diag/split_ougen_conv.json
"""
import json
import os
import sys
import time

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.stdout.reconfigure(encoding='utf-8')
import cdp_helper  # noqa: E402

URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=ougen_8'

JS = r"""(()=>{try{
  const m=window.__l2ModelRef(); const im=m.internalModel; const c=im.coreModel;
  const cv=document.querySelector('canvas'); const r=cv.getBoundingClientRect();
  const ppu=im.pixelsPerUnit||1, cux=im.width/ppu, cuy=im.height/ppu;
  const idx=633; const p=c.getDrawableVertexPositions(idx);
  const vs=[]; for(let k=0;k+1<p.length;k+=2) vs.push([p[k],p[k+1]]);
  const out={ canvas:{l:r.left,t:r.top,w:r.width,h:r.height},
    chain:[],
    verts:[] };
  // 父链
  let node=m; let depth=0;
  while(node && depth<8){
    out.chain.push({d:depth, type:node.constructor&&node.constructor.name,
      x:+((node.x===undefined?0:node.x)).toFixed(2), y:+((node.y===undefined?0:node.y)).toFixed(2),
      sx:+(node.scale?node.scale.x:1).toFixed(4), sy:+(node.scale?node.scale.y:1).toFixed(4),
      px:+(node.pivot?node.pivot.x:0).toFixed(2), py:+(node.pivot?node.pivot.y:0).toFixed(2),
      ax:+(node.anchor?node.anchor.x:0).toFixed(3)});
    node=node.parent; depth++;
  }
  for(const v of vs){
    const lpx=(v[0]+cux/2)*ppu, lpy=(cuy/2-v[1])*ppu;
    const g=m.toGlobal(new PIXI.Point(lpx,lpy));
    const pageFormula = r.left + m.x + (v[0]+cux/2)*ppu*m.scale.x;
    out.verts.push({ V:[+v[0].toFixed(2), +v[1].toFixed(2)],
                     localPx:[+lpx.toFixed(1), +lpy.toFixed(1)],
                     global:[+g.x.toFixed(1), +g.y.toFixed(1)],
                     pageX:+pageFormula.toFixed(1) });
  }
  return JSON.stringify(out);
}catch(e){return JSON.stringify({err:String(e),stack:String(e.stack||'')})}})()"""


def main():
    pg = cdp_helper.open_page(URL, win=(1400, 1000), tag='splitconv')
    t0 = time.time()
    while time.time() - t0 < 45:
        if pg.ev("String(window.__l2ShipParamOk===true)") == 'true':
            break
        time.sleep(0.5)
    time.sleep(2.5)
    raw = pg.ev(JS)
    d = json.loads(raw) if raw and raw.startswith('{') else {'raw': raw}
    print(json.dumps(d, ensure_ascii=False, indent=1))
    p = os.path.join(ROOT, '.diag', 'split_ougen_conv.json')
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    print('写出:', p)


if __name__ == '__main__':
    main()

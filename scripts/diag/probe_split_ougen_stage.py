#!/usr/bin/env python3
"""ougen_8 分屏线「在屏幕上到底在哪」——用 PIXI 自己的 toGlobal/toLocal 量，不用手推公式。

输出 .diag/split_ougen_stage.json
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
  const out={canvas:{l:r.left,t:r.top,w:r.width,h:r.height},
             vp:{w:innerWidth,h:innerHeight}, dpr:devicePixelRatio,
             mdl:{x:m.x,y:m.y,sx:m.scale.x,sy:m.scale.y},
             imSize:{w:im.width,h:im.height}, ppu:im.pixelsPerUnit};
  const idx=633; const p=c.getDrawableVertexPositions(idx);
  const vs=[]; for(let k=0;k+1<p.length;k+=2) vs.push([p[k],p[k+1]]);
  out.vertsV = vs.map(v=>[+v[0].toFixed(2), +v[1].toFixed(2)]);
  // PIXI 真实换算：模型局部像素 → 全局
  out.vertsLocalPx = vs.map(v=>[+(v[0]+im.width/2).toFixed(1), +(im.height/2-v[1]).toFixed(1)]);
  out.vertsGlobal = out.vertsLocalPx.map(([px,py])=>{
      const g=m.toGlobal(new PIXI.Point(px,py));
      return [+(g.x).toFixed(1), +(g.y).toFixed(1)];
  });
  // 逆：给屏幕点，问模型局部 → V
  const toV=(cx,cy)=>{ const lp=m.toLocal(new PIXI.Point(cx-r.left, cy-r.top));
      return [+(lp.x/im.pixelsPerUnit - (im.width/im.pixelsPerUnit)/2).toFixed(3),
              +((im.height/im.pixelsPerUnit)/2 - lp.y/im.pixelsPerUnit).toFixed(3)]; };
  out.probeV = { center: toV(r.left+r.width/2, r.top+r.height/2),
                 tl: toV(r.left+5, r.top+5) };
  out.splitDbg=[];
  for(const cy of [100,300,500,700,850]){
     const d=window.__l2SplitDbg(cy); if(d&&d[1]) out.splitDbg.push({cy:cy, cur:d[1].cur, sx:+d[1].sx.toFixed(1)});
  }
  out.pval=(()=>{const i=c.getParameterIndex('Param373'); return i<0?null:+c.getParameterValueByIndex(i).toFixed(4)})();
  return JSON.stringify(out);
}catch(e){return JSON.stringify({err:String(e),stack:String(e.stack||'')})}})()"""


def main():
    pg = cdp_helper.open_page(URL, win=(1400, 1000), tag='splitstage')
    t0 = time.time()
    while time.time() - t0 < 45:
        if pg.ev("String(window.__l2ShipParamOk===true)") == 'true':
            break
        time.sleep(0.5)
    time.sleep(2.5)
    raw = pg.ev(JS)
    d = json.loads(raw) if raw and raw.startswith('{') else {'raw': raw}
    print(json.dumps(d, ensure_ascii=False, indent=1))
    p = os.path.join(ROOT, '.diag', 'split_ougen_stage.json')
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    print('写出:', p)


if __name__ == '__main__':
    main()

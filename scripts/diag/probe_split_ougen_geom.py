#!/usr/bin/env python3
"""ougen_8 分屏线几何对账：把「标定解出的屏幕 x」与「真实渲染出的斜边像素」摆一起。"""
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
  const r=document.querySelector('canvas').getBoundingClientRect();
  const ppu=im.pixelsPerUnit||1, cux=im.width/ppu, cuy=im.height/ppu;
  const out={rect:{l:r.left,t:r.top,w:r.width,h:r.height}, ppu:ppu, cux:cux, cuy:cuy,
             mdlX:m.x, mdlY:m.y, scale:m.scale.x, imW:im.width, imH:im.height,
             dpr:window.devicePixelRatio};
  // 用真实顶点算遮罩左侧斜边的屏幕位置
  const idx=633;
  const p=c.getDrawableVertexPositions(idx);
  const V2S=(vx)=>r.left+m.x+(vx+cux/2)*ppu*m.scale.x;
  const Y2V=(cy)=>cuy/2-((cy-r.top)-m.y)/(ppu*m.scale.x);
  const V2SY=(vy)=>r.top+m.y+(cuy/2-vy)*ppu*m.scale.x;
  out.verts=[];
  for(let k=0;k+1<p.length;k+=2) out.verts.push([+p[k].toFixed(3), +p[k+1].toFixed(3),
      +V2S(p[k]).toFixed(1), +V2SY(p[k+1]).toFixed(1)]);
  out.splitDbg=window.__l2SplitDbg(400);
  out.splitDbg2=window.__l2SplitDbg(700);
  out.pval=(()=>{const i=c.getParameterIndex('Param373'); return i<0?null:+c.getParameterValueByIndex(i).toFixed(4)})();
  return JSON.stringify(out);
}catch(e){return JSON.stringify({err:String(e), stack:String(e.stack||'')})}})()"""


def main():
    pg = cdp_helper.open_page(URL, win=(1400, 1000), tag='splitgeo')
    t0 = time.time()
    while time.time() - t0 < 45:
        if pg.ev("String(window.__l2ShipParamOk===true)") == 'true':
            break
        time.sleep(0.5)
    time.sleep(2.5)
    d = json.loads(pg.ev(JS))
    print(json.dumps(d, ensure_ascii=False, indent=1))
    p = os.path.join(ROOT, '.diag', 'split_ougen_geom.json')
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    print('写出:', p)


if __name__ == '__main__':
    main()

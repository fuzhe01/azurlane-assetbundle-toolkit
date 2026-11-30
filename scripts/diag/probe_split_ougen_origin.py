#!/usr/bin/env python3
"""决定性实验：getDrawableVertexPositions 的**坐标口径**到底是什么。

Cubism 里 `getDrawableVertexPositions` 的原点有两种可能：
  A 画布左下角，单位 V（= canvas px / ppu），x∈[0,cux] y∈[0,cuy]
  B 画布中心，单位 V，x∈[-cux/2,cux/2] y∈[-cuy/2,cuy/2]
页面 P2V 输出的是 B 口径（x=px-cux/2, y=cuy/2-py）。

做法：取**全模型所有件**的顶点总包围盒，与画布尺寸对账。
一个占满视口的立绘，其总包围盒必然把画布包住 —— 只要看数值落在哪个区间即可判 A/B。

只读。输出 .diag/split_ougen_origin.json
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
  const ppu=im.pixelsPerUnit||1, cux=im.width/ppu, cuy=im.height/ppu;
  const n=c.getDrawableCount();
  let gx0=1e9,gy0=1e9,gx1=-1e9,gy1=-1e9, used=0;
  const per=[];
  for(let i=0;i<n;i++){
    let p=null; try{ p=c.getDrawableVertexPositions(i); }catch(e){ continue; }
    if(!p||p.length<4) continue;
    let x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;
    for(let k=0;k+1<p.length;k+=2){
      if(p[k]<x0)x0=p[k]; if(p[k]>x1)x1=p[k];
      if(p[k+1]<y0)y0=p[k+1]; if(p[k+1]>y1)y1=p[k+1]; }
    used++;
    if(x0<gx0)gx0=x0; if(x1>gx1)gx1=x1;
    if(y0<gy0)gy0=y0; if(y1>gy1)gy1=y1;
    if(i===633) per.push({i:i,x0:+x0.toFixed(2),y0:+y0.toFixed(2),x1:+x1.toFixed(2),y1:+y1.toFixed(2)});
  }
  // 模型在 PIXI 里的显示尺寸（canvas px）
  const r=document.querySelector('canvas').getBoundingClientRect();
  return JSON.stringify({
    ppu:ppu, cux:+cux.toFixed(3), cuy:+cuy.toFixed(3),
    imW:im.width, imH:im.height, used:used, total:n,
    model:{x:m.x,y:m.y,sx:m.scale.x,sy:m.scale.y,w:m.width,h:m.height},
    canvas:{l:r.left,t:r.top,w:r.width,h:r.height},
    globalBox:{x0:+gx0.toFixed(2), y0:+gy0.toFixed(2), x1:+gx1.toFixed(2), y1:+gy1.toFixed(2)},
    mask633: per,
    testA_leftBottom: { expectX:[0,+cux.toFixed(2)], expectY:[0,+cuy.toFixed(2)] },
    testB_center:     { expectX:[+(-cux/2).toFixed(2),+(cux/2).toFixed(2)],
                        expectY:[+(-cuy/2).toFixed(2),+(cuy/2).toFixed(2)] }
  });
}catch(e){return JSON.stringify({err:String(e),stack:String(e.stack||'')})}})()"""


def main():
    pg = None
    for attempt in range(4):
        try:
            pg = cdp_helper.open_page(URL, win=(1400, 1000), tag='splitorigin%d' % attempt)
            t0 = time.time()
            ok = False
            while time.time() - t0 < 45:
                if pg.ev("String(window.__l2ShipParamOk===true)") == 'true':
                    ok = True
                    break
                time.sleep(0.5)
            if ok:
                break
            raise RuntimeError('模型未就位')
        except Exception as e:  # noqa: BLE001
            print('  开页尝试 %d 失败: %s' % (attempt + 1, str(e)[:120]))
            time.sleep(2.5)
            pg = None
    if pg is None:
        raise RuntimeError('开页失败')
    time.sleep(2.0)
    raw = pg.ev(JS)
    d = json.loads(raw) if raw and raw.startswith('{') else {'raw': raw}
    print(json.dumps(d, ensure_ascii=False, indent=1))
    p = os.path.join(ROOT, '.diag', 'split_ougen_origin.json')
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    print('写出:', p)


if __name__ == '__main__':
    main()

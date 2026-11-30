#!/usr/bin/env python3
"""判定 ougen_8 的「分屏遮罩」到底是哪个 drawable —— 运行时差分扫描，不信导出表。

方法（载荷级）：把 Param373 设 lo / hi 各跑一次 core.update()，
逐 drawable 量顶点包围盒左边界 x 的位移，取「位移最大且 fan-in>0（真被当遮罩用）」的那个。
然后把这个遮罩的屏幕 x 与画布宽度对账。

只读（结束时复原参数）。输出 .diag/split_ougen_mask.json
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
  const r=document.querySelector('canvas').getBoundingClientRect();
  const mScale=m.scale.x;
  const V2S=(vx)=>r.left+m.x+(vx+cux/2)*ppu*mScale;
  const Y2V=(cy)=>cuy/2-((cy-r.top)-m.y)/(ppu*mScale);
  const pid='Param373';
  const ix=c.getParameterIndex(pid);
  if(ix<0) return JSON.stringify({err:'param missing'});
  const lo=c.getParameterMinimumValue(ix), hi=c.getParameterMaximumValue(ix);
  const saved=c.getParameterValueByIndex(ix);
  const n=c.getDrawableCount();
  const snap=(v)=>{
    c.setParameterValueById(pid,v); c.update();
    const out=new Array(n);
    for(let i=0;i<n;i++){
      try{ const p=c.getDrawableVertexPositions(i);
        if(!p||p.length<4){ out[i]=null; continue; }
        let x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;
        for(let k=0;k+1<p.length;k+=2){
          if(p[k]<x0)x0=p[k]; if(p[k]>x1)x1=p[k];
          if(p[k+1]<y0)y0=p[k+1]; if(p[k+1]>y1)y1=p[k+1]; }
        out[i]={x0:x0,y0:y0,x1:x1,y1:y1,vn:p.length/2};
      }catch(e){ out[i]=null; }
    }
    return out;
  };
  const A=snap(lo), B=snap(hi);
  c.setParameterValueById(pid,saved); c.update();
  // fan-in：哪些件被当遮罩
  const mm=c._model; const fan=Object.create(null);
  for(let i=0;i<n;i++){ const cnt=mm.drawables.maskCounts[i], arr=mm.drawables.masks[i];
    if(!arr) continue;
    for(let k=0;k<cnt;k++){ const mi=arr[k]; fan[mi]=(fan[mi]||0)+1; } }
  const cands=[];
  for(let i=0;i<n;i++){
    const a=A[i], b=B[i];
    if(!a||!b) continue;
    const dx0=Math.abs(b.x0-a.x0), dx1=Math.abs(b.x1-a.x1);
    if(dx0<0.05 && dx1<0.05) continue;
    cands.push({i:i, fan:fan[i]||0, vn:a.vn,
                dx0:+dx0.toFixed(3), dx1:+dx1.toFixed(3),
                a0:+a.x0.toFixed(2), a1:+a.x1.toFixed(2),
                b0:+b.x0.toFixed(2), b1:+b.x1.toFixed(2)});
  }
  cands.sort((p,q)=>(q.dx0-q.dx1)-(p.dx0-p.dx1));
  const maskCands=cands.filter(o=>o.fan>0);
  const best=maskCands[0]||cands[0]||null;
  const res={lo:lo,hi:hi,saved:+saved.toFixed(3), canvasW:r.width, scale:mScale,
             nCand:cands.length, top:cands.slice(0,10), maskTop:maskCands.slice(0,8),
             best:best};
  if(best){
    const a=A[best.i], b=B[best.i];
    res.bestGeom={lo:{x0:+a.x0.toFixed(2),y0:+a.y0.toFixed(2),x1:+a.x1.toFixed(2),y1:+a.y1.toFixed(2),
                      screenX0:+V2S(a.x0).toFixed(1), screenX1:+V2S(a.x1).toFixed(1)},
                  hi:{x0:+b.x0.toFixed(2),y0:+b.y0.toFixed(2),x1:+b.x1.toFixed(2),y1:+b.y1.toFixed(2),
                      screenX0:+V2S(b.x0).toFixed(1), screenX1:+V2S(b.x1).toFixed(1)}};
  }
  // 现用 splitMaskOf 选出的索引
  try{ res.splitMask=window.__l2SplitDbg? (window.__l2SplitDbg(400)||[])[1] : null; }catch(e){}
  return JSON.stringify(res);
}catch(e){return JSON.stringify({err:String(e),stack:String(e.stack||'')})}})()"""


def main():
    for attempt in range(3):
        try:
            pg = cdp_helper.open_page(URL, win=(1400, 1000), tag='splitmask')
            t0 = time.time()
            while time.time() - t0 < 45:
                if pg.ev("String(window.__l2ShipParamOk===true)") == 'true':
                    break
                time.sleep(0.5)
            time.sleep(3.0)
            raw = pg.ev(JS)
            break
        except Exception as e:  # noqa: BLE001
            print('attempt %d failed: %s' % (attempt, e))
            if attempt == 2:
                raise
            time.sleep(2.0)
    d = json.loads(raw) if raw and raw.startswith('{') else {'raw': raw}
    print(json.dumps(d, ensure_ascii=False, indent=1))
    p = os.path.join(ROOT, '.diag', 'split_ougen_mask.json')
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    print('写出:', p)


if __name__ == '__main__':
    main()

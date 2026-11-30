#!/usr/bin/env python3
"""口径判定：Cubism core 的 canvasinfo（画布像素/PPU/原点）vs 页面用的 im.width/ppu。

同时验证页面自己的 P2V 映射（localHit）在角色身上是否真的能命中判定区 ——
这决定「页面 V 空间口径」到底对不对。

只读。输出 .diag/split_ougen_canvas.json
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
  const md=c._model||{};
  const ci=md.canvasinfo||null;
  const out={};
  out.canvasinfo = ci ? Object.fromEntries(Object.entries(ci).map(([k,v])=>[k, (typeof v==='number')?+v: v])) : null;
  out.imW=im.width; out.imH=im.height; out.ppu=im.pixelsPerUnit;
  out.mdl={x:m.x,y:m.y,sx:m.scale.x,sy:m.scale.y,w:m.width,h:m.height};
  out.localBounds=(()=>{const b=m.getLocalBounds(); return {x:b.x,y:b.y,w:b.width,h:b.height}})();
  // 画布像素 vs 顶点单位
  const ciw=ci? ci.CanvasWidth : null, cih=ci? ci.CanvasHeight : null;
  const cip=ci? ci.PixelsPerUnit : null;
  out.derived={ canvasUnitsW: ciw&&cip? ciw/cip : null,
                canvasUnitsH: cih&&cip? cih/cip : null,
                imUnitsW: im.width/im.pixelsPerUnit,
                imUnitsH: im.height/im.pixelsPerUnit };
  // 页面 localHit 是否能在角色身上命中（走产品路径，不绕过）
  const r=document.querySelector('canvas').getBoundingClientRect();
  const probes=[];
  for(const [px,py] of [[0.5,0.5],[0.5,0.35],[0.5,0.7],[0.35,0.4],[0.65,0.4],[0.5,0.22]]){
    const cx=r.left+r.width*px, cy=r.top+r.height*py;
    let nm=null; try{ nm=window.__l2LocalHit? window.__l2LocalHit(cx,cy) : null; }catch(e){ nm='ERR'; }
    let all=null; try{ all=window.__l2LocalHitAll? window.__l2LocalHitAll(cx,cy) : null; }catch(e){}
    probes.push({px:px,py:py,cx:Math.round(cx),cy:Math.round(cy),
                 name:nm, nAll:(all&&all.length)||0,
                 topAll:(all||[]).slice(0,3).map(o=>o.name)});
  }
  out.probes=probes;
  return JSON.stringify(out);
}catch(e){return JSON.stringify({err:String(e),stack:String(e.stack||'')})}})()"""


def main():
    pg = None
    for attempt in range(4):
        try:
            pg = cdp_helper.open_page(URL, win=(1400, 1000), tag='splitcv%d' % attempt)
            t0 = time.time()
            while time.time() - t0 < 45:
                if pg.ev("String(window.__l2ShipParamOk===true)") == 'true':
                    time.sleep(2.5)
                    break
                time.sleep(0.5)
            else:
                raise RuntimeError('模型未就位')
            break
        except Exception as e:  # noqa: BLE001
            print('  开页尝试 %d 失败: %s' % (attempt + 1, str(e)[:110]))
            time.sleep(2.5)
            pg = None
    if pg is None:
        raise RuntimeError('开页失败')
    raw = pg.ev(JS)
    d = json.loads(raw) if raw and raw.startswith('{') else {'raw': raw}
    print(json.dumps(d, ensure_ascii=False, indent=1))
    p = os.path.join(ROOT, '.diag', 'split_ougen_canvas.json')
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    print('写出:', p)


if __name__ == '__main__':
    main()

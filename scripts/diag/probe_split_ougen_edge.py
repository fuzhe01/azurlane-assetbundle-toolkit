#!/usr/bin/env python3
"""ougen_8：截图 → 逐行找最强竖直边（分屏线的真实屏幕 x），与 __splitHitAt 的命中带对账。

不把图送进上下文，只输出数字。输出 .diag/split_ougen_edge.json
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
SHOT = os.path.join(ROOT, '.diag', 'split_ougen_edge.png')

HIT = r"""(()=>{try{
  const r=document.querySelector('canvas').getBoundingClientRect();
  const out={rect:{l:r.left,t:r.top,w:r.width,h:r.height}, rows:[]};
  for(const cy of [__CYS__]){
    // 在整幅画布上扫命中带
    const hits=[]; let best=null, bestd=1e9;
    for(let x=Math.round(r.left); x<r.left+r.width; x+=2){
      const q=window.__splitHitAt(x, cy);
      if(q){ hits.push(+x.toFixed(0));
             const d=Math.abs(x-q.sx); if(d<bestd){bestd=d; best={x:x, sx:+q.sx.toFixed(1)};} }
    }
    out.rows.push({cy:cy, n:hits.length, range: hits.length?[hits[0],hits[hits.length-1]]:null,
                   best:best, sx: (function(){const d=window.__l2SplitDbg(cy); return (d&&d[1]&&isFinite(d[1].sx))?+d[1].sx.toFixed(1):null})()});
  }
  return JSON.stringify(out);
}catch(e){return JSON.stringify({err:String(e)})}})()"""


def main():
    pg = cdp_helper.open_page(URL, win=(1400, 1000), tag='splitedge')
    t0 = time.time()
    while time.time() - t0 < 45:
        if pg.ev("String(window.__l2ShipParamOk===true)") == 'true':
            break
        time.sleep(0.5)
    time.sleep(3.0)
    print('Param373 =', pg.ev("""(()=>{try{const c=window.__l2ModelRef().internalModel.coreModel;
        const i=c.getParameterIndex('Param373');return i<0?'missing':String(+c.getParameterValueByIndex(i).toFixed(3))}catch(e){return 'ERR'}})()"""))
    pg.shot(SHOT)
    im = Image.open(SHOT).convert('L')
    W, H = im.size
    px = im.load()
    print('shot size', W, H)
    rows = {}
    for cy in (120, 250, 400, 550, 700, 830):
        if cy >= H:
            continue
        best, bx = 0, None
        for x in range(2, W - 2):
            d = abs(px[x + 1, cy] - px[x - 1, cy]) + abs(px[x + 2, cy] - px[x - 2, cy])
            if d > best:
                best, bx = d, x
        # 前 3 强
        cand = sorted(((abs(px[x + 1, cy] - px[x - 1, cy]) + abs(px[x + 2, cy] - px[x - 2, cy]), x)
                       for x in range(2, W - 2)), reverse=True)[:3]
        rows[cy] = {'edge': bx, 'mag': best, 'top3': [[m, x] for m, x in cand]}
    print('最强竖直边:', json.dumps(rows, ensure_ascii=False))

    cys = ','.join(str(c) for c in rows)
    hit = pg.ev(HIT.replace('__CYS__', cys))
    print('\n命中带:', hit)

    out = {'shot': SHOT, 'edges': rows, 'hits': json.loads(hit) if hit and hit.startswith('{') else hit}
    p = os.path.join(ROOT, '.diag', 'split_ougen_edge.json')
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print('写出:', p)


if __name__ == '__main__':
    main()

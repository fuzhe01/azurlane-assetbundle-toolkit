#!/usr/bin/env python3
"""定案探针：ougen_8「拖不动」的根因链，一次拿齐所有载荷。

问四件事：
 1. 播 idle1 / idle8 后 Param373 各是多少（曲线是否把它推回 0）
 2. 这两个值下 __splitHitAt 在画布内是否有命中带（有=sx 在画布内）
 3. splitCalib 的夹取区间 vMin/vMax 是多少（拖动被夹到哪）
 4. 像素实测：idle8 播完时被揭开区间的左端在哪，与 sx 是否吻合

只读。输出 .diag/split_ougen_final.json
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

ONE = r"""(()=>{try{
  const c=window.__l2ModelRef().internalModel.coreModel;
  const i=c.getParameterIndex('Param373');
  const v=+c.getParameterValueByIndex(i).toFixed(4);
  const d=window.__l2SplitDbg(500)||[];
  const row=d[1]||{};
  const r=document.querySelector('canvas').getBoundingClientRect();
  const hits={};
  for(const cy of [250,500,750]){
    const xs=[];
    for(let x=Math.round(r.left); x<r.left+r.width; x+=2){
      const q=window.__splitHitAt(x, cy); if(q) xs.push(x);
    }
    hits[cy]= xs.length? [xs[0], xs[xs.length-1], xs.length] : null;
  }
  return JSON.stringify({v:v, sx:(row.sx!==undefined?+row.sx.toFixed(1):null),
    band:row.band, calOk:row.calOk, hits:hits, cw:r.width, ch:r.height});
}catch(e){return JSON.stringify({err:String(e)})}})()"""

CAL = r"""(()=>{try{
  const c=window.__l2ModelRef().internalModel.coreModel;
  const d=window.__l2SplitDbg(500)||[];
  return JSON.stringify(d);
}catch(e){return JSON.stringify({err:String(e)})}})()"""

SETP = """(()=>{try{const c=window.__l2ModelRef().internalModel.coreModel;
  c.setParameterValueById('Param373',%s);c.update();return 'ok'}catch(e){return 'ERR'}})()"""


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
            print('  开页 %d 失败: %s' % (attempt + 1, str(e)[:110]))
            time.sleep(2.5)
    raise RuntimeError('开页失败')


def main():
    pg = open_ok('splfinal')
    res = {}
    for grp in ('idle1', 'idle8'):
        pg.ev("String(window.__l2play&&window.__l2play('%s'))" % grp)
        time.sleep(3.2)
        raw = pg.ev(ONE)
        res[grp] = json.loads(raw) if raw and raw.startswith('{') else {'raw': raw}
        print(grp, '->', raw)

    print('\nsplitCalib 明细:', pg.ev(CAL)[:600])

    # 像素：idle8 末态 vs 把 Param373 拉回 0 的差分区
    pg.ev("String(window.__l2play&&window.__l2play('idle8'))")
    time.sleep(3.2)
    f1 = os.path.join(D, 'split_final_idle8.png')
    pg.shot(f1)
    v8 = pg.ev("""(()=>{try{const c=window.__l2ModelRef().internalModel.coreModel;
      return String(+c.getParameterValueByIndex(c.getParameterIndex('Param373')).toFixed(3))}catch(e){return 'ERR'}})()""")
    pg.ev(SETP % 0)
    time.sleep(0.6)
    f0 = os.path.join(D, 'split_final_zero.png')
    pg.shot(f0)
    a = Image.open(f0).convert('RGB')
    b = Image.open(f1).convert('RGB')
    diff = ImageChops.difference(a, b).convert('L')
    px = diff.load()
    W, H = diff.size
    rows = {}
    for y in (200, 300, 400, 500, 600, 700):
        xs = [x for x in range(W) if px[x, y] > 14]
        rows[y] = [xs[0], xs[-1], len(xs)] if xs else None
    res['pixelDiffZero_vs_idle8'] = {'vIdle8': v8, 'rows': rows, 'size': [W, H]}
    print('\nidle8 末值 v=%s ; 0 与 idle8 的像素差分区:' % v8)
    for y, r in rows.items():
        print('   y=%-4d %s' % (y, r))

    p = os.path.join(D, 'split_ougen_final.json')
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print('写出:', p)


if __name__ == '__main__':
    main()

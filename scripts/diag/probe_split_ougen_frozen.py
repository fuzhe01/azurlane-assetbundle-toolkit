#!/usr/bin/env python3
"""干净仪器：冻结 ticker（消掉呼吸/物理噪声），只让 Param373 决定画面，
再逐行找「揭示边界」的屏幕 x。

为什么必须冻结：上一次实测被 idle 的呼吸+物理污染，相邻两档的最强竖直边
不单调（950→1019→713→630…），拿它当"线在哪"就是假读数。

冻结方式：app.ticker.stop() 之后每档手动 `internalModel.update(dt)` + `renderer.render(stage)`，
两次 render 之间不做 ticker 步进 ⇒ 画面只反映参数。

只读（结束恢复 ticker 与参数）。输出 .diag/split_ougen_frozen.json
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

FREEZE = """(()=>{try{
  const st=window.l2State||null;
  const app=(st&&st.app)||null;
  if(!app) return 'no-app';
  window.__fz={app:app, wasRunning:app.ticker.started};
  app.ticker.stop();
  return 'frozen:'+app.ticker.started;
}catch(e){return 'ERR '+e}})()"""

STEP = """(()=>{try{
  const fz=window.__fz; if(!fz) return 'no-fz';
  const m=window.__l2ModelRef(); const im=m.internalModel; const c=im.coreModel;
  c.setParameterValueById('Param373', %s);
  im.update(0.016);
  fz.app.renderer.render(fz.app.stage);
  const i=c.getParameterIndex('Param373');
  return String(+c.getParameterValueByIndex(i).toFixed(3));
}catch(e){return 'ERR '+e}})()"""

THAW = """(()=>{try{ const fz=window.__fz; if(fz&&fz.wasRunning) fz.app.ticker.start();
  const c=window.__l2ModelRef().internalModel.coreModel;
  c.setParameterValueById('Param373',0); window.__fz=null; return 'thawed';
}catch(e){return 'ERR '+e}})()"""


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


def col_grad(im, x, y0, y1, band=2):
    g = im.convert('L').load()
    s = 0
    for y in range(y0, y1):
        s += abs(g[x + band, y] - g[x - band, y])
    return s


def main():
    pg = open_ok('splfz')
    print('freeze:', pg.ev(FREEZE))
    time.sleep(0.4)

    vals = [0, 5, 10, 15, 20]
    edges = {}
    shots = {}
    for v in vals:
        got = pg.ev(STEP % v)
        time.sleep(0.25)
        f = os.path.join(D, 'split_fz_%02d.png' % v)
        pg.shot(f)
        shots[v] = f
        print('p=%-3s -> %s' % (v, got))

    ims = {v: Image.open(p) for v, p in shots.items()}
    W, H = ims[0].size
    print('size', W, H)
    bands = [(120, 200), (250, 330), (380, 460), (510, 590), (640, 720)]
    for v in vals:
        row = []
        for (y0, y1) in bands:
            sc = [(col_grad(ims[v], x, y0, y1), x) for x in range(300, 1270)]
            sc.sort(reverse=True)
            row.append((y0, sc[0][1], sc[0][0], [x for _, x in sc[:3]]))
        edges[v] = row
        print('p=%-3s ' % v + '  '.join('y%d:x=%d(s=%d)' % (y0, x, s) for y0, x, s, _ in row))

    # 冻结下的差分：相邻档的差分区左端
    from PIL import ImageChops
    print('\n相邻档差分（冻结后应当只有线附近变化）:')
    diffs = {}
    for a, b in zip(vals, vals[1:]):
        d = ImageChops.difference(ims[a].convert('RGB'), ims[b].convert('RGB')).convert('L')
        px = d.load()
        n = sum(1 for y in range(0, H, 4) for x in range(0, W, 4) if px[x, y] > 14)
        rows = {}
        for y in (150, 300, 450, 600, 750):
            xs = [x for x in range(W) if px[x, y] > 14]
            rows[y] = [xs[0], xs[-1], len(xs)] if xs else None
        diffs['%d_%d' % (a, b)] = {'n4': n, 'rows': rows}
        print('  %d->%d  n/16=%d  rows=%s' % (a, b, n, rows))

    out = {'edges': {str(k): v for k, v in edges.items()}, 'diffs': diffs,
           'size': [W, H]}
    p = os.path.join(D, 'split_ougen_frozen.json')
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print('thaw:', pg.ev(THAW))
    print('写出:', p)


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""ougen_8：Param373 从 0→20 的画面上**哪些像素**在变（定位分屏线的真实屏幕位置）。

只读（把参数设回原值）。输出 .diag/split_ougen_diff.json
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

SETP = """(()=>{try{ const c=window.__l2ModelRef().internalModel.coreModel;
  c.setParameterValueById('Param373', %s); c.update();
  const i=c.getParameterIndex('Param373');
  return String(+c.getParameterValueByIndex(i).toFixed(3));
}catch(e){return 'ERR '+e}})()"""


def main():
    pg = cdp_helper.open_page(URL, win=(1400, 1000), tag='splitdiff')
    t0 = time.time()
    while time.time() - t0 < 45:
        if pg.ev("String(window.__l2ShipParamOk===true)") == 'true':
            break
        time.sleep(0.5)
    time.sleep(3.0)
    # 停掉待机动作以免干扰
    pg.ev("try{window.__l2AiPause&&window.__l2AiPause(1)}catch(e){}")
    time.sleep(0.5)

    res = {}
    for v, tag in ((0, 'v0'), (10, 'v10'), (20, 'v20')):
        got = pg.ev(SETP % v)
        time.sleep(0.45)
        p = os.path.join(D, 'split_p373_%s.png' % tag)
        pg.shot(p)
        res[tag] = {'p': p, 'set': got}

    a = Image.open(res['v0']['p']).convert('RGB')
    b = Image.open(res['v20']['p']).convert('RGB')
    c = Image.open(res['v10']['p']).convert('RGB')
    print('size', a.size)

    def diffbox(x, y):
        d = ImageChops.difference(x, y).convert('L')
        px = d.load()
        W, H = d.size
        n = 0
        x0, y0, x1, y1 = 10 ** 9, 10 ** 9, -1, -1
        colmin = {}
        for yy in range(H):
            for xx in range(W):
                if px[xx, yy] > 12:
                    n += 1
                    if xx < x0: x0 = xx
                    if xx > x1: x1 = xx
                    if yy < y0: y0 = yy
                    if yy > y1: y1 = yy
                    colmin[xx] = colmin.get(xx, 0) + 1
        return {'changed': n, 'pct': round(100.0 * n / (W * H), 2),
                'box': [x0, y0, x1, y1] if n else None, 'colmin': colmin}

    d0 = diffbox(a, b)
    colmin = d0.pop('colmin')
    if colmin:
        top = sorted(colmin.items(), key=lambda kv: -kv[1])[:12]
        d0['hotColumns'] = [[int(k), int(v)] for k, v in top]
    res['diff_0_20'] = d0
    d1 = diffbox(a, c)
    d1.pop('colmin', None)
    res['diff_0_10'] = d1

    # 每行变化像素的最小 x（分屏线形状）
    d = ImageChops.difference(a, b).convert('L').load()
    W, H = a.size
    rows = {}
    for yy in (60, 120, 200, 300, 400, 500, 600, 700, 800):
        if yy >= H:
            continue
        mn = None
        cnt = 0
        for xx in range(W):
            if d[xx, yy] > 12:
                cnt += 1
                if mn is None:
                    mn = xx
        rows[yy] = {'minX': mn, 'n': cnt}
    res['rows'] = rows
    print(json.dumps({k: v for k, v in res.items() if k != 'rows'}, ensure_ascii=False, indent=1))
    print('rows:', json.dumps(rows, ensure_ascii=False))

    # 复原
    pg.ev("try{window.__l2AiPause&&window.__l2AiPause(0)}catch(e){}")
    pg.ev(SETP % 0)

    p = os.path.join(D, 'split_ougen_diff.json')
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print('写出:', p)


if __name__ == '__main__':
    main()

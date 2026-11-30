#!/usr/bin/env python3
"""ougen_8：把 Param373 从 0 扫到 20，用**相邻两档的像素差分边界**定位分屏线的真实屏幕 x。

判据用载荷（像素），不用状态标签。只读（结束时把参数复原）。
输出 .diag/split_ougen_sweep.json

为什么这样做：页面自带的 splitScreenX 是「标定顶点 → 手推 m.x/ppu/scale」，
一旦坐标系口径错，它给出的 sx 会落在画布外（实测 1930~2030，画布宽 1370）。
这轮用像素直接量出「线在哪」，才能判断页面公式是否可信。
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

STOP = """(()=>{try{
  // 停待机动作：把 action manager 的 ticker 计数当对照，只做「不播新动作」的处理
  window.__sweepStop=1; return 'ok';
}catch(e){return 'ERR'}})()"""


def main():
    pg = cdp_helper.open_page(URL, win=(1400, 1000), tag='splitsweep')
    t0 = time.time()
    while time.time() - t0 < 45:
        if pg.ev("String(window.__l2ShipParamOk===true)") == 'true':
            break
        time.sleep(0.5)
    time.sleep(3.0)

    vals = [0, 4, 8, 12, 16, 20]
    shots = {}
    for v in vals:
        got = pg.ev(SETP % v)
        time.sleep(0.5)
        p = os.path.join(D, 'split_sweep_%02d.png' % v)
        pg.shot(p)
        shots[v] = p
        print('p=%s set=%s -> %s' % (v, got, os.path.basename(p)))

    ims = {v: Image.open(p).convert('RGB') for v, p in shots.items()}
    W, H = ims[vals[0]].size
    print('size', W, H)

    rows_probe = [80, 160, 240, 320, 400, 480, 560, 640, 720, 800]
    out = {'size': [W, H], 'steps': []}
    for a, b in zip(vals, vals[1:]):
        d = ImageChops.difference(ims[a], ims[b]).convert('L')
        px = d.load()
        # 每行变化像素的 x 重心与最小/最大 x（差分区域 = 被揭开/遮住的那一条）
        rows = {}
        tot = 0
        for yy in rows_probe:
            if yy >= H:
                continue
            xs = [xx for xx in range(W) if px[xx, yy] > 14]
            tot += len(xs)
            if xs:
                rows[yy] = {'min': xs[0], 'max': xs[-1], 'n': len(xs),
                            'cog': int(sum(xs) / len(xs))}
            else:
                rows[yy] = None
        out['steps'].append({'from': a, 'to': b, 'changed': tot, 'rows': rows})
        print('step %s->%s changed=%d' % (a, b, tot))
        for yy, r in rows.items():
            print('   y=%-4d %s' % (yy, r))

    # 复原
    pg.ev(SETP % 0)
    p = os.path.join(D, 'split_ougen_sweep.json')
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print('写出:', p)


if __name__ == '__main__':
    main()

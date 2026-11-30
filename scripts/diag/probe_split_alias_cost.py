#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""probe_split_alias_cost.py — 量 C 手段（mask RT 4x MSAA）的运行代价：FPS / 每帧 blit / 显存。

复用 probe_split_alias_msaa.py 的 INSTALL 与 MEASURE，**不重复实现**（上一版自己抠模板被截断）。

判据：
  · fps      PIXI.Ticker.shared.FPS（页面自带统计）
  · blits    setupClippingContext 被调用次数（C 注入器计数）
  · vram     mask RT = S²×4；MSAA 额外 = S²×4×samples

用法：py -3 scripts/diag/probe_split_alias_cost.py
"""
import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8')

import cdp_helper  # noqa: E402
import importlib.util  # noqa: E402

_spec = importlib.util.spec_from_file_location('msaa_probe', os.path.join(HERE, 'probe_split_alias_msaa.py'))
_msaa = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_msaa)

BASE = os.environ.get('GALLERY_BASE', 'http://127.0.0.1:8777/gallery_v2')
OUT = os.path.join(ROOT, '.diag', 'splitalias')

FPS = """(()=>{try{
  var T=PIXI.Ticker.shared;
  var m=window.__l2ModelRef();
  var d=window.__msDbg;
  return JSON.stringify({
    tickerFPS:+((T.FPS||0).toFixed(1)),
    deltaMS:+((T.deltaMS||0).toFixed(2)),
    blits:(d&&d.blits)?d.blits():null,
    errs:(d&&d.errs)?d.errs():null,
    S:m?m.internalModel.renderer.getClippingMaskBufferSize():null,
    bw:m?m.internalModel.renderer.gl.drawingBufferWidth:null
  });
}catch(e){return JSON.stringify({err:String(e)})}})()"""


def run(tag, inject, samples=4, secs=8):
    print('\n-- %s (inject=%s samples=%s)' % (tag, inject, samples))
    pg = cdp_helper.open_page(BASE + '/index.html?ship=ougen_8', win=(1400, 1000), tag='cost_' + tag)
    try:
        if not _msaa.wait_ready(pg):
            return {'err': 'NOT_READY'}
        time.sleep(3.0)
        if inject:
            print('   install:', _msaa.ev(pg, _msaa.INSTALL % samples))
            time.sleep(2.5)
        time.sleep(2.0)
        acc = []
        for _ in range(secs):
            r = _msaa.ev(pg, FPS)
            try:
                acc.append(json.loads(r))
            except Exception:
                pass
            time.sleep(1.0)
        fps = [x['tickerFPS'] for x in acc if x.get('tickerFPS')]
        blits = [x['blits'] for x in acc if x.get('blits') is not None]
        last = acc[-1] if acc else {}
        out = {'fps_med': sorted(fps)[len(fps) // 2] if fps else None,
               'fps_min': min(fps) if fps else None,
               'fps_max': max(fps) if fps else None,
               'blits_total': blits[-1] if blits else None,
               'blits_delta': (blits[-1] - blits[0]) if len(blits) > 1 else None,
               'errs': last.get('errs'),
               'S': last.get('S'), 'bw': last.get('bw'),
               'n': len(acc)}
        print('   ', json.dumps(out, ensure_ascii=False))
        return out
    finally:
        try:
            pg.close()
        except Exception:
            pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--samples', type=int, default=4)
    ap.add_argument('--secs', type=int, default=8)
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    res = {'off': run('off', False, a.samples, a.secs),
           'on': run('on', True, a.samples, a.secs)}
    for k, v in res.items():
        if v.get('S'):
            S = v['S']
            v['mask_rt_mb'] = round(S * S * 4 / 1048576.0, 1)
            v['msaa_extra_mb'] = round(S * S * 4 * a.samples / 1048576.0, 1)
    p = os.path.join(OUT, 'cost.json')
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print('\n写出:', p)
    print('\n===== 代价 =====')
    for k, v in res.items():
        print('  %-4s fps(med/min/max)=%s/%s/%s  blits=%s(+%s/%ss)  errs=%s  RT=%sMB  MSAA%sx额外=%sMB'
              % (k, v.get('fps_med'), v.get('fps_min'), v.get('fps_max'),
                 v.get('blits_total'), v.get('blits_delta'), a.secs, v.get('errs'),
                 v.get('mask_rt_mb'), a.samples, v.get('msaa_extra_mb')))
    return 0


if __name__ == '__main__':
    sys.exit(main())

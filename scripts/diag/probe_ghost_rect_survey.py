# -*- coding: utf-8 -*-
"""probe_ghost_rect_survey.py — 「灰色虚影矩形块」取证前置勘察（不做判定，只确认仪器可用）。

## 为什么先做这一步
2026-11-18 那轮全部判据失效（`find_ghost_drawables` / `bisect_ghost` / `sweep_ghost_motions`
三个探针都自标「判据不可用」），其中一个共同原因是**仪器没先体检就开跑**。
技能 §25 把这一类总结为十三条仪器 bug。所以本轮先只做「能不能可靠地读写参数、能不能可靠截图」，
不掺任何假设。

## 本脚本回答四个问题
```
Q1 页面入口是否就绪      __l2ShipParamOk 是否 true（模型加载对了）
Q2 参数是否可写可读      touch_drag28 通过 `__l2DragTarget` 写入后，core 读回是否等于目标
                         （不直接用 setParameterValueById 探参数：页面每帧 paramExec 会覆写，
                          写进去立刻被冲掉 ⇒ 假阴性。走产品入口才等价于真实拖动）
Q3 drawable 规模         getDrawableCount / 画布尺寸 / pixelsPerUnit
Q4 截图链路是否可用      Page.captureScreenshot 能否取到非空 PNG，尺寸多大
```

## 用法
```
py -3 scripts/diag/probe_ghost_rect_survey.py
py -3 scripts/diag/probe_ghost_rect_survey.py --ship feiteliekaer_4 --param touch_drag28
```

## ⚠️ 出口与判据必须「调用一次并读返回值」（项目规则 6.5）
本脚本每个出口都打印实际返回值，不打印「已定义」。
"""
import argparse
import base64
import json
import os
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8')

import cdp_helper  # noqa: E402

BASE = os.environ.get('GALLERY_BASE', 'http://127.0.0.1:8777/gallery_v2')


def wait_model(pg, timeout=60):
    """等模型真正加载完。判据落 `__l2ShipParamOk`（本金皮肤参数是否 accept），不是「tabs 存在」。"""
    t0 = time.time()
    last = {}
    while time.time() - t0 < timeout:
        time.sleep(1.0)
        try:
            r = json.loads(pg.ev("""JSON.stringify((function(){try{
              var im=null; try{ im=window.__l2ModelRef().internalModel; }catch(e){}
              return {
                paramOk: !!window.__l2ShipParamOk,
                hasCore: !!(im && im.coreModel),
                nParam: (im&&im.coreModel)?im.coreModel.getParameterCount():0,
                skin: window.__l2SkinKey||null
              };
            }catch(e){return {err:String(e)}}})())""") or '{}')
        except Exception:
            continue
        last = r
        if r.get('paramOk') and r.get('hasCore') and r.get('nParam', 0) > 0:
            return r
    return last


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ship', default='feiteliekaer_4')
    ap.add_argument('--param', default='touch_drag28')
    ap.add_argument('--out', default=None)
    a = ap.parse_args()

    url = '%s/index.html?ship=%s' % (BASE, a.ship)
    out = a.out or os.path.join(ROOT, '.diag', 'ghost_rect')
    os.makedirs(out, exist_ok=True)

    print('URL:', url)
    pg = cdp_helper.open_page(url, win=(1400, 1000), tag='gsurvey')
    try:
        st = wait_model(pg)
        print('Q1 就绪:', json.dumps(st, ensure_ascii=False))

        # ---- Q3 drawable 规模 ----
        meta = json.loads(pg.ev("""JSON.stringify((function(){try{
          var im=window.__l2ModelRef().internalModel, c=im.coreModel;
          var pn=[], n=c.getParameterCount();
          for(var i=0;i<n;i++){ pn.push(String(c.getParameterId(i).getString())); }
          var idx=-1; for(var i=0;i<n;i++){ if(pn[i]===%s) idx=i; }
          var r=null;
          if(idx>=0) r={i:idx, min:c.getParameterMinimumValue(idx), max:c.getParameterMaximumValue(idx),
                        def:c.getParameterDefaultValue(idx), cur:c.getParameterValueByIndex(idx)};
          return {
            drawableCount: c.getDrawableCount(),
            paramCount: n,
            ppu: im.pixelsPerUnit, w: im.width, h: im.height,
            canvasW: (c.getCanvasWidth?c.getCanvasWidth():null),
            canvasH: (c.getCanvasHeight?c.getCanvasHeight():null),
            param: r,
            snapFlag: window.__l2SplitSnap,
            splitDbg: (window.__l2SplitDbg? window.__l2SplitDbg(300): null)
          };
        }catch(e){return {err:String(e), stack:(e&&e.stack)?String(e.stack).slice(0,300):null}}})())"""
                                     % json.dumps(a.param)) or '{}')
        print('Q3 规模:', json.dumps(meta, ensure_ascii=False)[:1200])
        if not meta.get('param'):
            print('!! 参数 %s 不在本模型参数表里' % a.param)
            return

        lo, hi = meta['param']['min'], meta['param']['max']

        # ---- Q2 参数可写可读 ----
        # 走产品入口：__l2DragTarget（每帧 paramExec.put(P_REL) 消费），不直接 set 到 core
        pg.ev("window.__l2SplitSnap=0")  # 关吸附，避免写完被吸回 parts 档位
        print('Q2 __l2SplitSnap 读回:', pg.ev("String(window.__l2SplitSnap)"))
        probes = [lo, (lo + hi) / 2.0, hi]
        ok_all = True
        for v in probes:
            pg.ev("(function(){window.__l2DragTarget=window.__l2DragTarget||Object.create(null);"
                  "window.__l2DragTarget[%s]=%r;return 1})()" % (json.dumps(a.param), float(v)))
            time.sleep(0.9)
            got = pg.ev("(function(){try{return String(window.__l2ModelRef().internalModel.coreModel"
                        ".getParameterValueById(%s))}catch(e){return 'ERR '+e}})()" % json.dumps(a.param))
            try:
                gf = float(got)
            except Exception:
                gf = None
            good = (gf is not None and abs(gf - float(v)) < 0.02)
            ok_all = ok_all and good
            print('   写 %8.3f → 读回 %-14s %s' % (v, got, 'OK' if good else 'MISMATCH'))

        # ---- Q4 截图链路 ----
        p = os.path.join(out, 'survey.png')
        pg.shot(p)
        sz = os.path.getsize(p) if os.path.exists(p) else 0
        from PIL import Image
        im = Image.open(p) if sz else None
        print('Q4 截图: %s  %d bytes  %s' % (p, sz, (im.size if im else 'NO FILE')))

        # 顺便把 touch_drag28 归位
        pg.ev("(function(){try{delete window.__l2DragTarget[%s]}catch(e){};return 1})()"
              % json.dumps(a.param))
        print('VERDICT: param_readback=%s' % ('OK' if ok_all else 'FAIL'))
    finally:
        pg.close()


if __name__ == '__main__':
    main()

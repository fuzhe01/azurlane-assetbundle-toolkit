# -*- coding: utf-8 -*-
"""probe_ghost_canvas_rect.py — 探明 Live2D 画布在页面上的精确矩形（截图要按它裁）。

## 为什么必须裁
整页截图含顶栏/控制条/右侧面板，3×3 分块里有一大半根本不是模型。
不裁的话「某格变亮」可能只是 UI 高亮，判据立刻失效。

## 取法（三条互相印证，取交集）
```
A  canvas 元素的 getBoundingClientRect（含 CSS 缩放，是**屏幕坐标**）
B  __l2SubRect()（页面自己算的 sub rect，供全屏/字幕用）
C  模型 wrapper 的 rect
```
本探针打印三者并给出「裁剪比例」（相对视口 0~1），供 `Page.captureScreenshot` 的 clip 使用。

用法：py -3 scripts/diag/probe_ghost_canvas_rect.py
"""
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

JS = r"""JSON.stringify((function(){try{
  var out={ dpr:window.devicePixelRatio, vw:innerWidth, vh:innerHeight };
  function R(el){ if(!el) return null; var r=el.getBoundingClientRect();
    return {x:+r.x.toFixed(1), y:+r.y.toFixed(1), w:+r.width.toFixed(1), h:+r.height.toFixed(1)}; }
  var cv=document.querySelector('#l2wrap canvas')||document.querySelector('canvas');
  out.canvasSel = cv? (cv.id||cv.className||'canvas') : null;
  out.canvas = R(cv);
  out.canvasAttr = cv? {w:cv.width, h:cv.height} : null;
  out.l2wrap = R(document.querySelector('#l2wrap'));
  try{ out.subRect = window.__l2SubRect? window.__l2SubRect(): null; }catch(e){ out.subRect='ERR '+e; }
  var m=null; try{ m=window.__l2ModelRef(); }catch(e){}
  if(m){ try{ var r=R(m); out.modelView = r; }catch(e){ out.modelView='ERR '+e; }
         try{ out.modelScale={x:+m.scale.x.toFixed(4), y:+m.scale.y.toFixed(4)}; }catch(e){} }
  return out;
}catch(e){return {err:String(e)}}})())"""


def main():
    pg = cdp_helper.open_page('%s/index.html?ship=feiteliekaer_4' % BASE,
                              win=(1400, 1000), tag='grect')
    try:
        for _ in range(70):
            time.sleep(1)
            if pg.ev("(function(){try{return window.__l2ShipParamOk?'y':'n'}catch(e){return 'n'}})()") == 'y':
                break
        time.sleep(2.5)
        d = json.loads(pg.ev(JS) or '{}')
        print(json.dumps(d, ensure_ascii=False, indent=1))
        cv = d.get('canvas')
        if cv and cv.get('w'):
            vw, vh = d['vw'], d['vh']
            print('裁剪比例 (x0,y0,x1,y1) = (%.4f, %.4f, %.4f, %.4f)'
                  % (cv['x'] / vw, cv['y'] / vh, (cv['x'] + cv['w']) / vw, (cv['y'] + cv['h']) / vh))
    finally:
        pg.close()


if __name__ == '__main__':
    main()

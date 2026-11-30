# -*- coding: utf-8 -*-
"""probe_ghost_ablate_api.py — 找出「能按 drawable 索引把某个件压成透明」的可用手段。

## 为什么需要
判据 G3（消融）要求「把候选 drawable 的 opacity 设为 0 ⇒ 矩形消失」。
但本项目的 core wrapper（pixi-live2d-display 的 Cubism4InternalModel.coreModel）
**只有 `getDrawableOpacity`，没有 `setDrawableOpacity`**（实测 undefined）。
所以必须先探明底层还有哪些入口，否则消融根本做不了。

## 候选入口（逐个探，打印实际类型）
```
A  window.Live2DCubismCore          官方 core，看有没有 csmSetDrawable* / 直接内存访问
B  core.__model (csm 指针)           若有，可试 _model.ptr / .wasm 内存视图
C  internalModel.renderer / .draw    若绘制循环可 hook，就按索引跳过
D  internalModel.coreModel._model    看是不是 WebAssembly 视图，有没有 drawableOpacities 指针
```
本探针只报告「有什么」，不猜。

用法：py -3 scripts/diag/probe_ghost_ablate_api.py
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
  var m=window.__l2ModelRef(), im=m.internalModel, c=im.coreModel;
  function keys(o){ if(!o) return null; try{ var s=[];
    for(var k in o){ s.push(k); } return s.slice(0,120); }catch(e){ return 'ERR '+e; } }
  var core=window.Live2DCubismCore||null;
  var coreKeys=null, csmFns=[];
  if(core){ coreKeys=Object.keys(core).slice(0,60);
    for(var k in core){ if(/^csm/i.test(k)&&/Drawable/i.test(k)) csmFns.push(k); } }
  var model=c._model;
  var modelInfo={ type: typeof model, ctor: model&&model.constructor&&model.constructor.name };
  if(model){ modelInfo.keys=keys(model);
    try{ modelInfo.hasPtr = ('ptr' in model); }catch(e){}
    try{ modelInfo.byteLength = model.byteLength||null; }catch(e){}
  }
  var imKeys=keys(im);
  var r=()=>null;
  try{ r = im.renderer||null; }catch(e){}
  return {
    coreExists: !!core,
    coreKeys: coreKeys,
    csmDrawableFns: csmFns,
    modelInfo: modelInfo,
    imKeys: imKeys,
    imCtor: im&&im.constructor&&im.constructor.name,
    rendererCtor: r&&r.constructor&&r.constructor.name,
    rendererKeys: keys(r),
    drawFn: (typeof im.draw),
    drawType: Object.prototype.toString.call(im.draw)
  };
}catch(e){return {err:String(e)}}})())"""


def dump(pg, js, label):
    out = pg.ev(js)
    print('==== %s ====' % label)
    try:
        d = json.loads(out or '{}')
        print(json.dumps(d, ensure_ascii=False, indent=1)[:5000])
    except Exception:
        print(str(out)[:3000])


def main():
    pg = cdp_helper.open_page('%s/index.html?ship=feiteliekaer_4' % BASE,
                              win=(1400, 1000), tag='gablate')
    try:
        for _ in range(60):
            time.sleep(1)
            if pg.ev("(function(){try{return window.__l2ShipParamOk?'y':'n'}catch(e){return 'n'}})()") == 'y':
                break
        time.sleep(2)
        dump(pg, JS, 'API surface')
    finally:
        pg.close()


if __name__ == '__main__':
    main()

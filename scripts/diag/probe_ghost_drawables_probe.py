# -*- coding: utf-8 -*-
"""probe_ghost_drawables_probe.py — 探明 `core._model.drawables` 的可写字段（消融手段落地前最后一步）。

## 背景
`probe_ghost_ablate_api.py` 结论：
```
core wrapper 只有 getDrawableOpacity，没有 setDrawableOpacity
core._model  = 官方 Cubism "Model" 包装，键为 [_ptr, parameters, parts, drawables, canvasinfo, update, release]
renderer     = CubismRenderer_WebGL，键含 _sortedDrawableIndexList / _drawableIndex
```
本探针确认 `_model.drawables` 上是否有可写的 `opacities` 浮点视图（官方 SDK 标准做法），
以及写进去之后 `core.getDrawableOpacity(i)` 是否立刻反映 —— 这是消融判据能否成立的前提。

## 判据（必须读返回值，不能看类型名）
```
1  `d.opacities` 是 Float32Array 且 length == drawableCount
2  改 `d.opacities[K]=0` 后，`core.getDrawableOpacity(K)` 立即读回 0
3  改完调 `core.update()` 后**仍然**是 0（否则说明 update 会覆写，需要在 update 之后写）
```

用法：py -3 scripts/diag/probe_ghost_drawables_probe.py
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


def main():
    pg = cdp_helper.open_page('%s/index.html?ship=feiteliekaer_4' % BASE,
                              win=(1400, 1000), tag='gdp')
    try:
        for _ in range(60):
            time.sleep(1)
            if pg.ev("(function(){try{return window.__l2ShipParamOk?'y':'n'}catch(e){return 'n'}})()") == 'y':
                break
        time.sleep(2)

        steps = [
            ('typeof _model',
             "(function(){try{var c=window.__l2ModelRef().internalModel.coreModel;"
             "return typeof c._model}catch(e){return 'ERR '+e}})()"),
            ('typeof drawables',
             "(function(){try{var d=window.__l2ModelRef().internalModel.coreModel"
             "._model.drawables;return Object.prototype.toString.call(d)}catch(e){return 'ERR '+e}})()"),
            ('drawables keys',
             "(function(){try{var d=window.__l2ModelRef().internalModel.coreModel._model.drawables;"
             "var ks=[];for(var k in d)ks.push(k);return ks.join(',')}catch(e){return 'ERR '+e}})()"),
            ('opacities len',
             "(function(){try{var d=window.__l2ModelRef().internalModel.coreModel._model.drawables;"
             "return String(d.opacities&&d.opacities.length)}catch(e){return 'ERR '+e}})()"),
            ('opacities ctor',
             "(function(){try{var d=window.__l2ModelRef().internalModel.coreModel._model.drawables;"
             "return Object.prototype.toString.call(d.opacities)}catch(e){return 'ERR '+e}})()"),
        ]
        for label, js in steps:
            print('%-18s -> %s' % (label, repr(pg.ev(js))[:300]))

        write_test = r"""(function(){try{
  var c=window.__l2ModelRef().internalModel.coreModel;
  var d=c._model.drawables, n=c.getDrawableCount();
  var idx=-1;
  for(var i=0;i<n;i++){ try{ if(c.getDrawableOpacity(i)>0.9 && c.getDrawableDynamicFlagIsVisible(i)){ idx=i; break; } }catch(e){} }
  if(idx<0) return 'no-opaque-drawable';
  var before=c.getDrawableOpacity(idx);
  if(!d.opacities) return 'no-opacities-idx'+idx;
  d.opacities[idx]=0.0;
  var a1=c.getDrawableOpacity(idx);
  c.update();
  var a2=c.getDrawableOpacity(idx);
  d.opacities[idx]=before; c.update();
  var a3=c.getDrawableOpacity(idx);
  return JSON.stringify({idx:idx, before:+before.toFixed(4), afterSet:+a1.toFixed(4),
                         afterUpdate:+a2.toFixed(4), restored:+a3.toFixed(4)});
}catch(e){return 'ERR '+e}})()"""
        print('%-18s -> %s' % ('write test', pg.ev(write_test)[:400]))
    finally:
        pg.close()


if __name__ == '__main__':
    main()

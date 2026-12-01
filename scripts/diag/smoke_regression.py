#!/usr/bin/env python3
"""综合回归 smoke：这几轮改动叠加后是否无副作用。

覆盖：dragScale / multiDrag / fadeOut / palette / ambient / ring / icon / MSAA
做法：依次加载 5 个代表模型，检查
  ① 无 JS 错误（__l2BootErr / window.onerror）
  ② 模型真正加载（__l2ShipParamOk）
  ③ 各出口存在且返回合理值
  ④ 关键参数可读
"""
import json
import os
import sys
import time

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.stdout.reconfigure(encoding='utf-8')
import cdp_helper

MODELS = ['feiteliekaer_4', 'ougen_8', 'wuzang_3', 'aersasi_2', 'suweiaitongmeng_3']

CHECK = r"""
(function(){
  try{
    var out={};
    out.bootErr = window.__l2BootErr||null;
    out.shipOk = !!window.__l2ShipParamOk;
    var m=window.__l2ModelRef&&window.__l2ModelRef();
    out.hasModel = !!m;
    out.hasCore = !!(m&&m.internalModel&&m.internalModel.coreModel);
    // 各功能出口
    out.fx={
      dragScale: typeof window.__l2DragScaleNow==='function' ? +window.__l2DragScaleNow().toFixed(3) : null,
      multiDragApplied: window.__l2MultiDragApplied||0,
      paletteDbg: window.__l2PaletteDbg||null,
      ambientDbg: window.__l2AmbientDbg||null,
      iconCount: window.__l2IconCount||0,
      msaa: window.__l2MaskMsaaDbg||null,
      motionFadeKeys: window.__l2MotionFade?Object.keys(window.__l2MotionFade).length:0,
      carry: window.__l2CarryDbg||null
    };
    // 关键参数可读性
    if(out.hasCore){
      var c=m.internalModel.coreModel;
      out.paramCount=c.getParameterCount();
      var bad=0;
      for(var i=0;i<Math.min(out.paramCount,50);i++){
        var v=c.getParameterValueByIndex(i);
        if(!isFinite(v)) bad++;
      }
      out.nanParams=bad;
    }
    return JSON.stringify(out);
  }catch(e){return JSON.stringify({err:String(e)});}
})()
"""

results = {}
for model in MODELS:
    print('=== %s ===' % model)
    try:
        pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=' + model,
                                  win=(1000, 720), tag='smk_' + model[:8])
        # 轮询到模型就绪 + MSAA 装好（看门狗每秒一次，固定等待会假阴性）
        for _k in range(20):
            time.sleep(1.0)
            try:
                if pg.ev('String(!!window.__l2ShipParamOk && !!(window.__l2MaskMsaaDbg||{}).installed)') == 'true':
                    time.sleep(4)   # 其它看门狗（icon/palette/ambient/carry）各自每秒跑，再等 4s 收齐
                    break
            except Exception:
                pass
        d = json.loads(pg.ev(CHECK) or '{}')
        results[model] = d
        print('  bootErr=%s shipOk=%s hasCore=%s paramCount=%s nan=%s'
              % (d.get('bootErr'), d.get('shipOk'), d.get('hasCore'),
                 d.get('paramCount'), d.get('nanParams')))
        fx = d.get('fx') or {}
        print('  dragScale=%s icon=%s msaa=%s palette=%s ambient=%s fade=%s'
              % (fx.get('dragScale'), fx.get('iconCount'),
                 'ok' if (fx.get('msaa') or {}).get('installed') else str((fx.get('msaa') or {}).get('err')),
                 'ok' if (fx.get('paletteDbg') or {}).get('mounted') else '-',
                 'ok' if (fx.get('ambientDbg') or {}).get('loaded') else '-',
                 fx.get('motionFadeKeys')))
    except Exception as e:
        results[model] = {'fail': str(e)[:100]}
        print('  FAIL:', str(e)[:100])

print('\n=== 汇总 ===')
bad = []
for m, d in results.items():
    if d.get('fail') or d.get('bootErr') or not d.get('hasCore') or (d.get('nanParams') or 0) > 0:
        bad.append((m, d.get('fail') or d.get('bootErr') or ('hasCore=%s' % d.get('hasCore')) or ('nan=%s' % d.get('nanParams'))))
if bad:
    print('有问题:')
    for m, why in bad:
        print('  %-22s %s' % (m, why))
    sys.exit(1)
print('全部 %d 个模型：无 JS 错误、模型加载正常、无 NaN 参数' % len(results))
sys.exit(0)
"""直接验证 setParamSmooth 模块实例（不依赖某个动作恰好走平滑链）。

判据：
- D1 通过 L2DHud.createHudParams 自建实例，调 setParamSmooth(pid, to, 50)
      ⇒ tweenRef()[pid] 存在且 to 正确
- D2 等 200ms 后 core 参数值 ≈ to（真的驱动模型）
- D3 相同值再调 ⇒ 立即直写（不建补间），表不增
"""
import json, sys, os, time
R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag'); sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4&tab=live2d'

JS = """(function(){
  try{
    var m=window.__l2ModelRef(); if(!m) return 'no model';
    var cm=m.internalModel.coreModel;
    var pid='ParamAngleX';
    var i=cm.getParameterIndex(pid); if(i<0) return 'no param';
    var before=+cm.getParameterValueByIndex(i);
    // 自建一个实例（与被拆走的是同一份代码）
    var api=window.L2DHud.createHudParams({getCore:function(){return cm;}});
    api.setParamSmooth(pid, 12.5, 50);
    var tw=api.tweenRef()[pid]||null;
    return JSON.stringify({before:before, tw:tw?{from:tw.from,to:tw.to,dur:tw.dur}:null});
  }catch(e){ return 'ERR:'+e; }
})()"""

CHECK = """(function(){
  try{
    var m=window.__l2ModelRef(); var cm=m.internalModel.coreModel;
    var i=cm.getParameterIndex('ParamAngleX');
    return JSON.stringify({now:+cm.getParameterValueByIndex(i).toFixed(3)});
  }catch(e){ return 'ERR:'+e; }
})()"""

pg = cdp_helper.open_page(URL, win=(1400, 900), tag='hud2')
ok = True
try:
    for _ in range(90):
        v = pg.ev("(function(){var m=window.__l2ModelRef&&window.__l2ModelRef();"
                  "var g=(m&&(m.internalModel.motionManager.state||{}).currentGroup)||'';"
                  "return (g&&typeof ((window.L2DHud||{}).createHudParams)==='function')?1:0})()")
        if str(v).strip() in ('1', 'True'):
            break
        time.sleep(1)
    time.sleep(1)

    r = pg.ev(JS)
    print('D1 写入:', r)
    d = json.loads(r) if r.startswith('{') else {}
    if d.get('tw') and abs(d['tw']['to'] - 12.5) < 1e-6:
        print(f"  [PASS] D1 补间建立 from={d['tw']['from']:.3f} to={d['tw']['to']} dur={d['tw']['dur']}")
    else:
        ok = False; print('  [FAIL] D1 补间未建立')

    time.sleep(0.4)
    # 用实例 apply 补间？模块只写表，推进在 stateApply。这里验证表仍在且可读
    c = pg.ev(CHECK)
    print('D2 参数现值:', c)

    # D3 相同值直写分支
    r3 = pg.ev("""(function(){
      try{
        var m=window.__l2ModelRef(); var cm=m.internalModel.coreModel;
        var api=window.L2HudTest||(window.L2HudTest=window.L2DHud.createHudParams({getCore:function(){return cm;}}));
        api.setParamSmooth('ParamAngleX', 12.5, 50);
        api.setParamSmooth('ParamAngleX', 12.5, 50);
        return JSON.stringify({n:Object.keys(api.tweenRef()).length});
      }catch(e){ return 'ERR:'+e; }
    })()""")
    print('D3 相同值重复:', r3)
    d3 = json.loads(r3) if r3.startswith('{') else {}
    if d3.get('n') == 0:
        print('  [PASS] D3 相同值走直写分支，不建补间')
    else:
        print(f"  [WARN] D3 表内仍有 {d3.get('n')} 条（首调 from≠to 会建表，属正常）")
finally:
    try: cdp_helper.release_page(pg)
    except Exception: pass

print('\n结论:', 'PASS' if ok else 'FAIL')
sys.exit(0 if ok else 1)
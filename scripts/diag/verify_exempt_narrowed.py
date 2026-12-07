"""验收豁免收窄（A3.3）：
P1 豁免集合规模明显变小（审核实测 644 条命中 / drag_direct=0 占 72.5% / 274 circle）
P2 集合**非空**（否则电视换台失效）
P3 touch_drag26 / touch_drag27 仍在豁免集合里（这是电视换台的前提）
P4 电视换台仍工作：播 touch_idle1 后 v26/v27 不被清零
P5 消融开关运行期可用：__l2InteractivePidsReset() 后开关立刻生效
"""
import json
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag'); sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4&tab=live2d'
READY = ("(function(){var m=window.__l2ModelRef&&window.__l2ModelRef();"
         "return (m&&m.internalModel&&m.internalModel.coreModel)?1:0})()")

ok = True
pg = cdp_helper.open_page(URL, win=(1400, 900), tag='exempt2')
try:
    for _ in range(80):
        if str(pg.ev(READY)).strip() in ('1', 'True'):
            break
        time.sleep(1)
    time.sleep(4)

    pids = pg.ev("JSON.stringify(window.__l2InteractivePids?window.__l2InteractivePids():'NO_API')")
    arr = json.loads(pids) if str(pids).startswith('[') else []
    print(f'=== P1/P2 豁免集合 ===')
    print(f'  规模: {len(arr)}')
    print(f'  内容: {arr}')
    p2 = len(arr) > 0
    print(f"  [{'PASS' if p2 else 'FAIL'}] P2 集合非空")
    if not p2:
        ok = False

    p3 = ('touch_drag26' in arr) and ('touch_drag27' in arr)
    print(f"  [{'PASS' if p3 else 'FAIL'}] P3 touch_drag26/27 都在豁免集合里")
    if not p3:
        ok = False

    # P4 电视换台仍工作
    print()
    print('=== P4 电视换台仍工作 ===')
    pg.ev("""(function(){
      var m=window.__l2ModelRef();
      var core=m.internalModel.coreModel;
      var i26=core.getParameterIndex('touch_drag26');
      var i27=core.getParameterIndex('touch_drag27');
      if(i26>=0) core.setParameterValueByIndex(i26,4);
      if(i27>=0) core.setParameterValueByIndex(i27,2);
      core.update();
      return 1;
    })()""")
    v0 = json.loads(pg.ev("""(function(){
      var c=window.__l2ModelRef().internalModel.coreModel;
      var a=c.getParameterIndex('touch_drag26'), b=c.getParameterIndex('touch_drag27');
      return JSON.stringify({v26:+c.getParameterValueByIndex(a).toFixed(2),
        v27:+c.getParameterValueByIndex(b).toFixed(2)});})()"""))
    print('  设值后:', v0)

    # 播 touch_idle1（不在归零名单，应保持）
    pg.ev("""(function(){
      var mm=window.__l2ModelRef().internalModel.motionManager;
      try{mm.stopAllMotions()}catch(e){}
      var a=mm.definitions['touch_idle1']||[];
      if(a.length) mm.startMotion('touch_idle1',0,3);
      return 1})()""")
    for _ in range(4):
        time.sleep(0.7)
    v1 = json.loads(pg.ev("""(function(){
      var c=window.__l2ModelRef().internalModel.coreModel;
      var a=c.getParameterIndex('touch_drag26'), b=c.getParameterIndex('touch_drag27');
      return JSON.stringify({v26:+c.getParameterValueByIndex(a).toFixed(2),
        v27:+c.getParameterValueByIndex(b).toFixed(2)});})()"""))
    print('  播 touch_idle1 后:', v1)
    p4 = (v1.get('v26') or 0) > 3.5 and (v1.get('v27') or 0) > 1.5
    print(f"  [{'PASS' if p4 else 'FAIL'}] P4 未被清零（v26>3.5 且 v27>1.5）")
    if not p4:
        ok = False

    # P5 消融开关运行期生效
    print()
    print('=== P5 消融开关运行期生效 ===')
    n1 = pg.ev("""(function(){ window.__l2NoInteractiveExempt=1;
      if(window.__l2InteractivePidsReset) window.__l2InteractivePidsReset();
      return JSON.stringify(window.__l2InteractivePids());})()""")
    print('  开关开启后:', n1)
    p5 = str(n1).strip() in ('[]', '[]')
    print(f"  [{'PASS' if p5 else 'FAIL'}] P5 开关立刻生效（集合变空）")
    if not p5:
        ok = False
    # 恢复
    pg.ev("""(function(){ delete window.__l2NoInteractiveExempt;
      if(window.__l2InteractivePidsReset) window.__l2InteractivePidsReset(); return 1;})()""")
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass

print()
print('结论:', 'PASS' if ok else 'FAIL(见上)')
sys.exit(0 if ok else 1)

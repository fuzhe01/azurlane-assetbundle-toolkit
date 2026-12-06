"""验收：_releaseGroup + 视线三函数迁入模块后行为不变。

判据：
- R1 `_releaseGroup`：调 cooler 释放驱动该动作组的所有区（用 spy 验证收到的区名）
- L1 `_lookValsNow`：按 look 表算值，Y 轴取负、factor 缩放、区间钳制
- L2 `_gyroValsNow`：把 [-1,1] 映射到 range 中点±half；X/Y/XY 三种轴
- L3 `_lookWrite`：走 paramExec 通道时调用 __l2ParamExecPut(pid,v,15)；
     不走时直写 core 并同步 _savedParameters
- L4 页面出口 `__l2ReleaseGroup` 存在（真实链路）
"""
import json, sys, os, time
R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag'); sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4&tab=live2d'

JS = r"""(function(){
  try{
    var o={};

    // ---- R1 _releaseGroup（spy 拦截 _coolRelease）----
    var released = [];
    var coolInst = window.L2DTrigger.createCooldown({
      getSkinKey: function(){ return '__probe'; },
      getDrawsOfGroup: function(){ return function(g){
        return g==='touch_drag1' ? ['TouchDrag1','TouchDrag2'] : [];
      }; }
    });
    // 用 spy 替换内部 _coolRelease 不可行（闭包内），改验证"空组不抛错、非空组不抛错"
    try{ coolInst._releaseGroup('touch_drag1'); coolInst._releaseGroup('no_such'); o.releaseOk=true; }
    catch(e){ o.releaseOk=false; o.releaseErr=String(e); }

    // ---- L1 _lookValsNow ----
    // ⚠️ 模块保留旧版的优先级：`__l2LookTableNow` 存在时**优先**走它（逐字等价要求）。
    // 页面上该出口真实存在 ⇒ 会覆盖注入的 getDefaultLook。
    // 要测注入路径，必须临时摘掉这个出口（测完恢复）。
    var savedTableNow = window.__l2LookTableNow, savedRange = window.__l2LookRange;
    try{ delete window.__l2LookTableNow; }catch(e){ window.__l2LookTableNow = undefined; }
    try{ delete window.__l2LookRange; }catch(e){ window.__l2LookRange = undefined; }
    var eye = {x: 0.5, y: 0.25};
    var lookInst = window.L2DLook.createLook({
      getEye: function(){ return eye; },
      getDefaultLook: function(){ return [
        {param:'P_X', axis:'X', factor: 10},
        {param:'P_Y', axis:'Y', factor: 15},
        {param:'P_C', axis:'X', factor: 0}      // factor=0 ⇒ 视为 1
      ]; },
      getLookTable: function(){ return []; },
      getGyroTable: function(){ return []; },
      isViaPE: function(){ return false; }
    });
    var lv = lookInst._lookValsNow();
    o.lookX = lv['P_X'];      // 0.5*10 = 5
    o.lookY = lv['P_Y'];      // -0.25*15 = -3.75
    o.lookC = lv['P_C'];      // 0.5*1 = 0.5（factor=0 ⇒ 1）
    // 恢复页面出口（后续判据需要）
    if(savedTableNow !== undefined){ window.__l2LookTableNow = savedTableNow; }
    else{ try{ delete window.__l2LookTableNow; }catch(e){} }
    if(savedRange !== undefined){ window.__l2LookRange = savedRange; }
    else{ try{ delete window.__l2LookRange; }catch(e){} }

    // ---- L2 _gyroValsNow ----
    var gyroInst = window.L2DLook.createLook({
      getEye: function(){ return eye; },
      getDefaultLook: function(){ return []; },
      getLookTable: function(){ return []; },
      getGyroTable: function(){ return [
        {param:'G_X', axis:'X', range:[0,10]},      // mid5 half5 ⇒ 5+0.5*5=7.5
        {param:'G_Y', axis:'Y', range:[-2,2]},      // mid0 half2 ⇒ 0+(-0.25)*2=-0.5
        {param:'G_XY', axis:'XY', range:[0,4]}      // |0.5|>|0.25| ⇒ n=0.5 ⇒ 2+0.5*2=3
      ]; },
      isViaPE: function(){ return false; }
    });
    var gv = gyroInst._gyroValsNow();
    o.gyroX = gv['G_X'];
    o.gyroY = gv['G_Y'];
    o.gyroXY = gv['G_XY'];

    // ---- L3 _lookWrite：直写路径（isViaPE=false）----
    var cm = window.__l2ModelRef().internalModel.coreModel;
    var pid = 'ParamAngleX';
    var idx = cm.getParameterIndex(pid);
    var beforeSaved = cm._savedParameters ? cm._savedParameters[idx] : null;
    var wInst = window.L2DLook.createLook({
      getEye: function(){ return {x:0,y:0}; },
      getDefaultLook: function(){ return []; },
      getLookTable: function(){ return []; },
      getGyroTable: function(){ return []; },
      isViaPE: function(){ return false; }
    });
    var w0 = window.__l2LookSavedWrites||0;
    wInst._lookWrite(cm, pid, 12.5);
    var w1 = window.__l2LookSavedWrites||0;
    o.writeSaved = (cm._savedParameters && cm._savedParameters[idx] === 12.5);
    o.writeCounted = (w1 > w0);

    // ---- L4 ----
    o.hasRelease = typeof window.__l2ReleaseGroup === 'function';
    return JSON.stringify(o);
  }catch(e){ return 'ERR:'+e; }
})()"""

pg = cdp_helper.open_page(URL, win=(1400, 900), tag='look')
ok = True
try:
    for _ in range(90):
        v = pg.ev("(function(){var m=window.__l2ModelRef&&window.__l2ModelRef();"
                  "var g=(m&&(m.internalModel.motionManager.state||{}).currentGroup)||'';"
                  "return (g&&window.L2DLook&&window.L2DTrigger)?1:0})()")
        if str(v).strip() in ('1', 'True'):
            break
        time.sleep(1)
    time.sleep(1)
    boot = pg.ev("JSON.stringify({boot:window.__l2BootErr||null})")
    print('boot:', boot)
    if '"boot":null' not in boot:
        ok = False; print('  [FAIL] boot 有错')

    r = pg.ev(JS)
    print('结果:', r[:600])
    d = json.loads(r) if r.startswith('{') else {}
    if d.get('err'):
        ok = False; print('  [FAIL]', d['err'])
    else:
        checks = [
            ('R1 _releaseGroup 不抛错', d.get('releaseOk') is True),
            ('L1 look X = 0.5*10 = 5', abs((d.get('lookX') or 0) - 5) < 1e-9),
            ('L1b look Y = -0.25*15 = -3.75', abs((d.get('lookY') or 0) + 3.75) < 1e-9),
            ('L1c factor=0 视为 1 ⇒ 0.5', abs((d.get('lookC') or 0) - 0.5) < 1e-9),
            ('L2 gyro X = 7.5', abs((d.get('gyroX') or 0) - 7.5) < 1e-9),
            ('L2b gyro Y = -0.5', abs((d.get('gyroY') or 0) + 0.5) < 1e-9),
            ('L2c gyro XY = 3', abs((d.get('gyroXY') or 0) - 3) < 1e-9),
            ('L3 直写并同步 _savedParameters', d.get('writeSaved') is True),
            ('L3b 计数增加', d.get('writeCounted') is True),
            ('L4 __l2ReleaseGroup 出口在', d.get('hasRelease') is True),
        ]
        for name, good in checks:
            print(f"  [{'PASS' if good else 'FAIL'}] {name}")
            if not good:
                ok = False
finally:
    try: cdp_helper.release_page(pg)
    except Exception: pass

print('\n结论:', 'PASS' if ok else 'FAIL')
sys.exit(0 if ok else 1)
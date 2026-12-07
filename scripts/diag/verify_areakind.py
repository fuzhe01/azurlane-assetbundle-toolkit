"""验收：areaKind 迁入 l2d_util.js 后行为不变。

判据：
- K1 touch_drag12 → drag12
- K2 touchdrag12 → drag12
- K3 TouchIdle1 → idle1（大小写归一 + 只剥 touch 前缀）
- K4 空串 → 空串
- K5 util 版本号
"""
import json, sys, os, time
R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag'); sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4&tab=live2d'

JS = r"""(function(){try{
  var u=window.L2DUtil; if(!u||!u.areaKind) return JSON.stringify({err:'L2DUtil.areaKind missing'});
  return JSON.stringify({
    boot: window.__l2BootErr||null,
    d1: u.areaKind('touch_drag12'),
    d2: u.areaKind('touchdrag12'),
    d3: u.areaKind('TouchIdle1'),
    d4: u.areaKind(''),
    d5: u.areaKind(null),
    v: u._version
  });
}catch(e){return 'ERR:'+e}})()"""

READY = ("(function(){var m=window.__l2ModelRef&&window.__l2ModelRef();"
         "var g=(m&&(m.internalModel.motionManager.state||{}).currentGroup)||'';"
         "return (g&&window.L2DUtil)?1:0})()")

pg = cdp_helper.open_page(URL, win=(1280, 800), tag='ak')
ok = True
try:
    for _ in range(60):
        if str(pg.ev(READY)).strip() in ('1', 'True'):
            break
        time.sleep(1)
    time.sleep(1)
    r = pg.ev(JS)
    print('结果:', r)
    d = json.loads(r) if r.startswith('{') else {}
    if d.get('err'):
        ok = False; print('  [FAIL]', d['err'])
    else:
        for n, good in [
            ('boot 干净', d.get('boot') is None),
            ('touch_drag12 → drag12', d.get('d1') == 'drag12'),
            ('touchdrag12 → drag12', d.get('d2') == 'drag12'),
            ('TouchIdle1 → idle1', d.get('d3') == 'idle1'),
            ('空串 → 空串', d.get('d4') == ''),
            ('null → 空串', d.get('d5') == ''),
            ('util 版本 4', d.get('v') == 4),
        ]:
            print(f"  [{'PASS' if good else 'FAIL'}] {n}")
            if not good:
                ok = False
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass

print('\n结论:', 'PASS' if ok else 'FAIL')
sys.exit(0 if ok else 1)
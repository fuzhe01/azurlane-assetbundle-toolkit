"""验收：l2d_util.js 三个纯函数（构造输入型判据）。"""
import json, sys, os, time
R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag'); sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4&tab=live2d'

JS = r"""(function(){
  try{
    var u=window.L2DUtil; if(!u) return JSON.stringify({err:'L2DUtil missing'});
    var o={};
    // U1 _type3NeedMs：顶层 time 优先 / cell 兜底 / 都无=0
    o.t3_top  = u._type3NeedMs({time:0.4},{time:0.9});   // 400
    o.t3_cell = u._type3NeedMs({},{time:0.9});           // 900
    o.t3_none = u._type3NeedMs({},{});                   // 0
    // U2 rectOf
    o.rect = u.rectOf([[1,2],[5,8],[3,4]]);              // x0=1 x1=5 y0=2 y1=8
    // U3 inView：完全在内 / 完全在外 / 跨边界
    o.in_in    = u.inView({x0:1,y0:1,x1:5,y1:5}, 100, 100);
    o.in_out   = u.inView({x0:200,y0:200,x1:300,y1:300}, 100, 100);
    o.in_edge  = u.inView({x0:90,y0:1,x1:110,y1:5}, 100, 100);
    // U4 clampPanValue：超出限值被夹 / 未超不变
    o.clamp_big = u.clampPanValue(999, 100, 50);         // lim=60 ⇒ 60
    o.clamp_ok  = u.clampPanValue(10, 100, 50);          // 10
    return JSON.stringify(o);
  }catch(e){ return 'ERR:'+e; }
})()"""

pg = cdp_helper.open_page(URL, win=(1400, 900), tag='util')
ok = True
try:
    for _ in range(90):
        v = pg.ev("(function(){var m=window.__l2ModelRef&&window.__l2ModelRef();"
                  "return (m&&window.L2DUtil)?1:0})()")
        if str(v).strip() in ('1', 'True'):
            break
        time.sleep(1)
    time.sleep(1)
    boot = pg.ev("JSON.stringify({boot:window.__l2BootErr||null})")
    print('boot:', boot)
    if '"boot":null' not in boot:
        ok = False; print('  [FAIL] 页面 boot 有错')

    r = pg.ev(JS)
    print('结果:', r[:500])
    d = json.loads(r) if r.startswith('{') else {}
    if d.get('err'):
        ok = False; print('  [FAIL]', d['err'])
    else:
        checks = [
            ('U1 顶层 time 优先', d.get('t3_top') == 400),
            ('U1 cell 兜底', d.get('t3_cell') == 900),
            ('U1 都无=0', d.get('t3_none') == 0),
            ('U2 rectOf', d.get('rect') == {'x0': 1, 'x1': 5, 'y0': 2, 'y1': 8}),
            ('U3 完全在内', d.get('in_in') is True),
            ('U3 完全在外', d.get('in_out') is False),
            ('U3 跨边界', d.get('in_edge') is True),
            ('U4 超限被夹=60', abs(d.get('clamp_big', 0) - 60) < 1e-9),
            ('U4 未超不变=10', abs(d.get('clamp_ok', 0) - 10) < 1e-9),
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
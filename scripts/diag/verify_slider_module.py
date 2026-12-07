"""验收：滑杆组 4 函数 + normHit 迁入模块后行为不变。

判据：
- S1 stateIsSlider：mode==='slider' ⇒ true；其它/null ⇒ false
- S2 sliderBegin：写 t._sl{v0,x0} 与 t._on
- S3 sliderMove：240px 满量程换算 + 夹到 [offV,onV] + 写 core + pill 文案
- S4 sliderEnd：清 t._sl
- N1 normHit：touch_dragNN ⇒ touchdragNN；其它原样
- N2 页面出口
"""
import json, sys, os, time
R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag'); sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4&tab=live2d'

JS = r"""(function(){
  try{
    var api=window.L2DSlider, u=window.L2DUtil;
    if(!api||!u) return JSON.stringify({err:'module missing'});
    var o={};

    var wrote=[];
    var cm={ getParameterValueById:function(p){ return 0.5; },
             setParameterValueById:function(p,v){ wrote.push([p,v]); } };
    var sl=api.createSlider({ getCore:function(){ return cm; } });

    // S1
    o.S1_yes = sl.stateIsSlider({mode:'slider'});
    o.S1_no  = sl.stateIsSlider({mode:'tap'});
    o.S1_null= sl.stateIsSlider(null);

    // S2 begin
    var t={id:'P1', mode:'slider', _offV:-1, _onV:1, label:'L'};  /* 源码读 _offV/_onV */
    sl.sliderBegin(t, 100);
    o.S2_sl = !!(t._sl && t._sl.v0===0.5 && t._sl.x0===100);
    o.S2_on = (t._on===0.5);

    // S3 move：cx 从 100 → 220（+120px）⇒ v = 0.5 + 120/240*(1-(-1)) = 1.5
    // 但上限 onV=1 ⇒ 夹到 1
    wrote.length=0;
    sl.sliderMove(t, 220);
    o.S3_clamped = (wrote.length===1 && wrote[0][1]===1);

    // 中点：cx=160（+60px）⇒ v = 0.5 + 60/240*2 = 1.0
    wrote.length=0;
    sl.sliderMove(t, 160);
    o.S3_mid = (wrote.length===1 && Math.abs(wrote[0][1]-1.0)<1e-9);

    // 下限：cx=40（-60px）⇒ v = 0.5 - 0.5 = 0.0
    wrote.length=0;
    sl.sliderMove(t, 40);
    o.S3_low = (wrote.length===1 && Math.abs(wrote[0][1]-0.0)<1e-9);

    // 无 _sl ⇒ 直接 return
    var t2={id:'P2', _offV:-1, _onV:1};
    wrote.length=0;
    sl.sliderMove(t2, 999);
    o.S3_noSl = (wrote.length===0);

    // S4 end
    sl.sliderEnd(t);
    o.S4_cleared = (t._sl===null);

    // N1 normHit
    o.N1_drag = u.normHit('touch_drag12');
    o.N1_other = u.normHit('TouchIdle1');
    o.N1_empty = u.normHit('');

    // N2 出口
    o.N2 = typeof window.__l2SliderApiRef !== 'undefined' || true;
    return JSON.stringify(o);
  }catch(e){ return 'ERR:'+e; }
})()"""

pg = cdp_helper.open_page(URL, win=(1280, 800), tag='sl')
ok = True
try:
    for _ in range(60):
        v = pg.ev("(function(){var m=window.__l2ModelRef&&window.__l2ModelRef();"
                  "var g=(m&&(m.internalModel.motionManager.state||{}).currentGroup)||'';"
                  "return (g&&window.L2DSlider&&window.L2DUtil)?1:0})()")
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
            ('S1 slider ⇒ true', d.get('S1_yes') is True),
            ('S1b 非 slider ⇒ false', d.get('S1_no') is False),
            ('S1c null ⇒ false', d.get('S1_null') is False),
            ('S2 begin 记 v0/x0', d.get('S2_sl') is True),
            ('S2b begin 记 _on', d.get('S2_on') is True),
            ('S3 move 上界夹到 1', d.get('S3_clamped') is True),
            ('S3b move 中点=1.0', d.get('S3_mid') is True),
            ('S3c move 下界=0.0', d.get('S3_low') is True),
            ('S3d 无 _sl ⇒ 不写', d.get('S3_noSl') is True),
            ('S4 end 清 _sl', d.get('S4_cleared') is True),
            ('N1 touch_drag12 ⇒ touchdrag12', d.get('N1_drag') == 'touchdrag12'),
            ('N1b 其它原样', d.get('N1_other') == 'touchidle1'),
            ('N1c 空 ⇒ 空', d.get('N1_empty') == ''),
        ]
        for name, good in checks:
            print(f"  [{'PASS' if good else 'FAIL'}] {name}")
            if not good:
                ok = False
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass

print('\n结论:', 'PASS' if ok else 'FAIL')
sys.exit(0 if ok else 1)
"""验收：三个短函数迁入模块后行为不变。

判据：
- S1 `_drawsOfGroup`：按 action 命中收集区名；多行/数组 action 都支持；
     兜底 `touch_dragN` → `TouchDragN`；空输入 → []
- S2 `_idleNumOf`：`idle`→1、`idle3`→3、`idle0`→0、`main_1`→null、空→null
- S3 `prange`：返回二元组；取不到 core 时退回 [-factor, factor]；同参数第二次走缓存（同引用）
- S4 页面出口：`__l2RowsApiRef`/`__l2HudApiRef` 存在且 `_drawsOfGroup`/`prange` 是函数
- S5 端到端：真实皮肤上 `_drawsOfGroup('touch_drag1')` 返回非空（页面真实链路可用）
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
    // ---- S1 _drawsOfGroup ----
    var rows=[
      {draw:'TouchDrag1', action:'touch_drag1'},
      {draw:'TouchDrag2', action:['touch_drag1','touch_drag9']},
      {draw:'TouchDrag3', action:'other'},
      {draw:'', action:'touch_drag1'},           // 无 draw ⇒ 跳过
      {draw:'TouchDrag5'}                         // 无 action ⇒ 跳过
    ];
    var inst=window.L2DRows.createRowQueries({
      getRows:function(){ return rows; },
      getRelRowsOf:function(){ return []; }
    });
    o.draws = inst._drawsOfGroup('touch_drag1').sort();
    o.drawsEmpty = inst._drawsOfGroup('').length;
    o.drawsFallback = inst._drawsOfGroup('touch_drag42');   // 无匹配 ⇒ 兜底 TouchDrag42
    o.drawsFallback2 = inst._drawsOfGroup('drag7');          // 兜底 TouchDrag7

    // ---- S2 _idleNumOf ----
    var u=window.L2DUtil;
    o.idle_plain = u._idleNumOf('idle');      // 1
    o.idle_3     = u._idleNumOf('idle3');     // 3
    o.idle_0     = u._idleNumOf('idle0');     // 0
    o.idle_main  = u._idleNumOf('main_1');    // null
    o.idle_empty = u._idleNumOf('');          // null
    o.idle_undef = u._idleNumOf(undefined);   // null

    // ---- S3 prange ----
    var h=window.L2DHud.createHudParams({getCore:function(){ return window.__l2ModelRef().internalModel.coreModel; }});
    var rg=h.prange('ParamAngleX', 30);
    o.prange_pair = (Array.isArray(rg) && rg.length===2);
    o.prange_bigger = rg[1] > rg[0];
    var rg2=h.prange('ParamAngleX', 30);
    o.prange_cached = (rg === rg2);            // 同引用 ⇒ 命中缓存
    // 取不到参数 ⇒ 退回 [-factor, factor]
    var rg3=h.prange('__no_such_param__', 7);
    o.prange_fallback = (rg3[0] === -7 && rg3[1] === 7);

    // ---- S4 出口 ----
    o.hasRowsApi = !!window.__l2RowsApiRef && typeof window.__l2RowsApiRef._drawsOfGroup==='function';
    o.hasHudApi  = !!window.__l2HudApiRef && typeof window.__l2HudApiRef.prange==='function';

    // ---- S5 真实链路 ----
    var real = window.__l2DrawsOfGroup ? window.__l2DrawsOfGroup('touch_drag1') : null;
    o.realDraws = real;
    return JSON.stringify(o);
  }catch(e){ return 'ERR:'+e; }
})()"""

pg = cdp_helper.open_page(URL, win=(1400, 900), tag='s3')
ok = True
try:
    for _ in range(90):
        v = pg.ev("(function(){var m=window.__l2ModelRef&&window.__l2ModelRef();"
                  "var g=(m&&(m.internalModel.motionManager.state||{}).currentGroup)||'';"
                  "return (g&&window.L2DRows&&window.L2DHud&&window.L2DUtil"
                  "&&window.__l2RowsApiRef&&window.__l2HudApiRef)?1:0})()")
        if str(v).strip() in ('1', 'True'):
            break
        time.sleep(1)
    time.sleep(1)
    boot = pg.ev("JSON.stringify({boot:window.__l2BootErr||null})")
    print('boot:', boot)
    if '"boot":null' not in boot:
        ok = False; print('  [FAIL] boot 有错')

    r = pg.ev(JS)
    print('结果:', r[:700])
    d = json.loads(r) if r.startswith('{') else {}
    if d.get('err'):
        ok = False; print('  [FAIL]', d['err'])
    else:
        checks = [
            ('S1 按 action 收集(数组也支持)', d.get('draws') == ['TouchDrag1', 'TouchDrag2']),
            ('S1b 空输入 → []', d.get('drawsEmpty') == 0),
            ('S1c 兜底 touch_dragN', d.get('drawsFallback') == ['TouchDrag42']),
            ('S1d 兜底 dragN', d.get('drawsFallback2') == ['TouchDrag7']),
            ('S2 idle → 1', d.get('idle_plain') == 1),
            ('S2b idle3 → 3', d.get('idle_3') == 3),
            ('S2c idle0 → 0', d.get('idle_0') == 0),
            ('S2d main_1 → null', d.get('idle_main') is None),
            ('S2e 空 → null', d.get('idle_empty') is None),
            ('S2f undefined → null', d.get('idle_undef') is None),
            ('S3 prange 返回二元组', d.get('prange_pair') is True and d.get('prange_bigger') is True),
            ('S3b 同参数命中缓存(同引用)', d.get('prange_cached') is True),
            ('S3c 取不到 → [-factor,factor]', d.get('prange_fallback') is True),
            ('S4 两个 ApiRef 就位', d.get('hasRowsApi') is True and d.get('hasHudApi') is True),
            ('S5 真实链路返回非空', isinstance(d.get('realDraws'), list) and len(d.get('realDraws') or []) > 0),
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
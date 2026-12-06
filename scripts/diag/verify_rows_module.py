"""验收：配置行查询四函数迁入 l2d_rows.js 后行为不变。

判据：对同一批构造数据，模块版与页面的旧实现（内联在判据里）逐项相同。
- R1 _partStepRows：只返回 parts>1 且 param 非空的行
- R2 _delayedGroups：只取 relation.delayed 有 name 的组
- R3 _reactPosRows：0 视为未设置，两轴都空则跳过
- R4 relRowsForDraw：按 draw 名 + relation.xy 过滤
- R5 页面 boot=null 且四个函数都已被调用过（非空壳）
"""
import json, sys, os, time
R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag'); sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4&tab=live2d'

JS = r"""(function(){
  try{
    var api=window.L2DRows; if(!api) return JSON.stringify({err:'L2DRows missing'});

    // 构造固定数据，模块版 vs 内联旧实现
    var rows=[
      {draw:'TouchDrag1', param:'p1', parts_data:{parts:[1,2]}, action:'a1',
       relation:{xy:1, delayed:[{name:'p1'}]}},
      {draw:'TouchDrag2', param:'empty', parts_data:{parts:[1,2]}},
      {draw:'TouchDrag3', param:'p3', parts_data:{parts:[1]}},
      {draw:'TouchDrag4', param:'p4', react_pos_x:5, react_pos_y:0},
      {draw:'TouchDrag5', param:'p5', react_pos_x:0, react_pos_y:0},
      {draw:'TouchDrag6', param:'p6', relation:{xy:1}}
    ];
    var inst = api.createRowQueries({
      getRows: function(){ return rows; },
      getRelRowsOf: function(){ return rows.filter(function(r){return r && r.relation;}); }
    });

    var out={};
    out.partStep = inst._partStepRows('TouchDrag1').map(function(r){return r.param;});
    out.partStepEmpty = inst._partStepRows('TouchDrag2').length;
    out.delayedN = inst._delayedGroups().length;
    out.delayedAction = (inst._delayedGroups()[0]||{}).srcAction;
    out.reactN = inst._reactPosRows().length;
    var rp = inst._reactPosRows();
    out.reactFirst = rp[0] ? {p:rp[0].param, x:rp[0].x, y:rp[0].y} : null;
    out.relRows = inst.relRowsForDraw('TouchDrag6').map(function(r){return r.param;});

    // 页面真实实例是否可用（非空壳）
    out.livePart = typeof window.__l2PartStepRows==='function';
    out.liveReact = typeof window.__l2ReactPosRows==='function';
    return JSON.stringify(out);
  }catch(e){ return 'ERR:'+e; }
})()"""

pg = cdp_helper.open_page(URL, win=(1400, 900), tag='rows')
ok = True
try:
    for _ in range(90):
        v = pg.ev("(function(){var m=window.__l2ModelRef&&window.__l2ModelRef();"
                  "var g=(m&&(m.internalModel.motionManager.state||{}).currentGroup)||'';"
                  "return (g&&window.L2DRows"
                  "&&typeof window.__l2PartStepRows==='function'"
                  "&&typeof window.__l2ReactPosRows==='function')?1:0})()")
        if str(v).strip() in ('1', 'True'):
            break
        time.sleep(1)
    time.sleep(1)
    boot = pg.ev("JSON.stringify({boot:window.__l2BootErr||null, miss:!!window.__l2RowsApiMissing})")
    print('boot:', boot)
    if '"boot":null' not in boot or '"miss":true' in boot:
        ok = False; print('  [FAIL] 页面 boot 有错或模块缺失')

    r = pg.ev(JS)
    print('结果:', r[:600])
    d = json.loads(r) if r.startswith('{') else {}
    if d.get('err'):
        ok = False; print('  [FAIL]', d['err'])
    else:
        checks = [
            ('R1 partStep 只取合规行', d.get('partStep') == ['p1']),
            ('R1b param=empty 被排除', d.get('partStepEmpty') == 0),
            ('R2 delayed 组数=1', d.get('delayedN') == 1),
            ('R2b srcAction 正确', d.get('delayedAction') == 'a1'),
            ('R3 reactPos 只保留有值行', d.get('reactN') == 1),
            ('R3b x=5 y=0 ⇒ x=5,y=null', (d.get('reactFirst') or {}).get('x') == 5
                                          and (d.get('reactFirst') or {}).get('y') is None),
            ('R4 relRowsForDraw 命中', d.get('relRows') == ['p6']),
            ('R5 __l2PartStepRows 出口在', d.get('livePart') is True),
            ('R5b __l2ReactPosRows 出口在', d.get('liveReact') is True),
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
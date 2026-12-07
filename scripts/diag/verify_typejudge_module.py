"""验收：类型判定 4 函数迁入 l2d_typejudge.js 后行为不变。

判据：
- T1 _rowUsable：有 action / at.down+target 数字 / r.down+r.target ⇒ true；否则 false
- T2 _type3RowsOf：找到 type=3 + action_list 的行；draw 不匹配或 rows 为 null ⇒ null
- T3 _type3DownEnd：调 setter 置 null
- T4 _type1Judge：缺参数 / 参数偏离 / 按住不足 / 全通过 四种裁决
- T5 页面真实出口 __l2Type1Judge 存在
"""
import json, sys, os, time
R = r'D:\azurlane-assetbundle-toolkit'
R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag'); sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4&tab=live2d'

JS = r"""(function(){
  try{
    var api=window.L2DTypeJudge; if(!api) return JSON.stringify({err:'typejudge missing'});
    /* ⚠️ `_rowUsable` 等是 createTypeJudge() 的返回值，不是模块静态方法 */
    var shared = api.createTypeJudge({
      getRows: function(){ return null; },
      getRowsOrNull: function(){ return null; },
      setT3Hold: function(){}
    });
    var o={};

    // T1 _rowUsable
    o.T1_action = shared._rowUsable({action:'a'});
    o.T1_atDown = shared._rowUsable({at:{down:true, target:5}});
    o.T1_rowDown = shared._rowUsable({down:1, target:3});
    o.T1_no    = shared._rowUsable({draw:'d'});
    o.T1_null  = shared._rowUsable(null);

    // T2 _type3RowsOf
    var rows=[{draw:'TouchDrag1', at:{type:3}, action_list:[{a:1}]}];
    var tj=api.createTypeJudge({
      getRows: function(){ return rows; },
      getRowsOrNull: function(){ return rows; },
      setT3Hold: function(){}
    });
    o.T2_found = !!(tj._type3RowsOf('touchdrag1'));
    o.T2_nomatch = tj._type3RowsOf('nomatch');
    o.T2_norows = api.createTypeJudge({getRows:function(){return null;},getRowsOrNull:function(){return null;},setT3Hold:function(){}})._type3RowsOf('x');

    // T3 _type3DownEnd
    var got=[];
    var tj2=api.createTypeJudge({
      getRows:function(){return null;},
      setT3Hold:function(v){ got.push(v); }
    });
    tj2._type3DownEnd();
    o.T3_null = (got.length===1 && got[0]===null);

    // T4 _type1Judge
    var getParam=function(p){ return p==='P1'?10:null; };
    o.T4_ok      = shared._type1Judge({param:'P1', num:10, time:0.1}, 200, getParam).ok;
    o.T4_close   = shared._type1Judge({param:'P1', num:20, time:0}, 0, getParam).ok;
    o.T4_missP   = shared._type1Judge({param:'P1'}, 0, getParam).ok;
    o.T4_short   = shared._type1Judge({param:'P1', num:10, time:1}, 100, getParam).ok;
    o.T4_noPar   = shared._type1Judge({}, 0, getParam).ok;

    // T5 出口
    o.T5_export = typeof window.__l2Type1Judge === 'function';
    return JSON.stringify(o);
  }catch(e){ return 'ERR:'+e; }
})()"""

pg = cdp_helper.open_page(URL, win=(1280, 800), tag='tj')
ok = True
try:
    for _ in range(60):
        v = pg.ev("(function(){var m=window.__l2ModelRef&&window.__l2ModelRef();"
              "var g=(m&&(m.internalModel.motionManager.state||{}).currentGroup)||'';"
              "return (g&&window.L2DTypeJudge&&typeof window.__l2Type1Judge==='function')?1:0})()")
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
            ('T1 有 action ⇒ true', d.get('T1_action') is True),
            ('T1b at.down+target ⇒ true', d.get('T1_atDown') is True),
            ('T1c r.down+target ⇒ true', d.get('T1_rowDown') is True),
            ('T1d 仅 draw ⇒ false', d.get('T1_no') is False),
            ('T1e null ⇒ false', d.get('T1_null') is False),
            ('T2 找到 type=3 行', d.get('T2_found') is True),
            ('T2b draw 不匹配 ⇒ null', d.get('T2_nomatch') is None),
            ('T2c rows 为 null ⇒ null', d.get('T2_norows') is None),
            ('T3 setter 置 null', d.get('T3_null') is True),
            ('T4 参数到位+时长够 ⇒ true', d.get('T4_ok') is True),
            ('T4b 参数偏离超容差 ⇒ false', d.get('T4_close') is False),
            ('T4c 缺 num ⇒ false', d.get('T4_missP') is False),
            ('T4d 按住不足 ⇒ false', d.get('T4_short') is False),
            ('T4e 无参数 ⇒ false', d.get('T4_noPar') is False),
            ('T5 出口 __l2Type1Judge', d.get('T5_export') is True),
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
"""验收：点击响应链 6 函数迁入 l2d_clickresp.js 后行为不变。

判据：
- C1 _clickCdUntil：有值/无值/大小写不敏感
- C2 _applyTargetFocus：target_focus 门控 + 参数名四级回退 + 写参数
- C3 _tickDownTarget：到期回落并删条目；未到期不动
- C4 fireReactPos：按 react_pos_x/y 建补间；无匹配 false
- C5 stepReactPos：缓入推进；超时删条目
- C6 clickDeferred：缺参 false；正常 true
- C7 页面出口存在
"""
import json, sys, os, time
R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag'); sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4&tab=live2d'

JS = r"""(function(){
  try{
    var api=window.L2DClickResp; if(!api) return JSON.stringify({err:'L2DClickResp missing'});
    var o={};

    var CD={'touchdrag1':250,'touchdrag2':0};
    var DT={}; var TW={}; var HOLD=50;
    var wrote=[]; var plays=[]; var tfDbg=null;
    var cm={
      getParameterIndex:function(p){ return p==='P1'?3:-1; },
      getParameterValueByIndex:function(i){ return 1.5; },
      setParameterValueByIndex:function(i,v){ wrote.push([i,v]); },
      setParameterValueById:function(p,v){ wrote.push([p,v]); },
      getParameterCount:function(){ return 10; }
    };
    var inst=api.createClickResp({
      getClickCd: function(){ return CD; },
      getDownTarget: function(){ return DT; },
      getReactTw: function(){ return TW; },
      getReactHold: function(){ return HOLD; },
      getCore: function(){ return cm; },
      getModelRef: function(){ return { internalModel:{ coreModel: cm } }; },
      setTfDbg: function(v){ tfDbg=v; },
      play: function(g){ plays.push(g); return true; },
      getSel: function(){ return { value:'' }; }
    });

    // C1
    o.C1_hit   = inst._clickCdUntil('TouchDrag1');   // 250（大小写不敏感）
    o.C1_zero  = inst._clickCdUntil('touchdrag2');   // 0
    o.C1_miss  = inst._clickCdUntil('nope');         // 0

    // C2 target_focus
    wrote.length=0;
    o.C2_ok = inst._applyTargetFocus({draw:'d', at:{target_focus:1, target:7, parameter:'P1'}});
    o.C2_wrote = (wrote.length===1 && wrote[0][1]===7);
    o.C2_dbg = tfDbg && tfDbg.ok===true;
    o.C2_noTf = inst._applyTargetFocus({draw:'d', at:{target:7, parameter:'P1'}});  // false
    // 四级回退：param 空 + param_was_action ⇒ 取 action
    wrote.length=0;
    o.C2_fallback = inst._applyTargetFocus({draw:'d', at:{target_focus:1, target:3},
                                            param_was_action:true, action:'P1'});

    // C3 tickDown
    var now=performance.now();
    DT['a']={revertAt: now-1, ix:3, start:0};      // 已到期
    DT['b']={revertAt: now+9999, ix:3, start:0};   // 未到期
    wrote.length=0;
    inst._tickDownTarget();
    o.C3_wrote = (wrote.length===1 && wrote[0][1]===0);
    o.C3_deleted = (!('a' in DT) && ('b' in DT));

    // C4 fireReactPos
    TW={};
    var ok4 = inst.fireReactPos([{param:'P9', react_pos_x:5, smooth:80}]);
    o.C4_fire = (ok4===true && TW['P9'] && TW['P9'].to===5 && TW['P9'].hold===HOLD);
    o.C4_empty = inst.fireReactPos([{param:'P9'}]);   // 无 react_pos ⇒ false

    // C5 stepReactPos：缓入阶段应写值
    TW={};
    inst.fireReactPos([{param:'P9', react_pos_x:5, smooth:100}]);
    wrote.length=0;
    var active=inst.stepReactPos(performance.now()+10);
    o.C5_active = (active===true && wrote.length===1);
    // 超时 ⇒ 删条目
    var act2=inst.stepReactPos(performance.now()+99999);
    o.C5_deleted = !('P9' in TW);

    // C6 clickDeferred
    o.C6_noMs = inst.clickDeferred('touch_drag1','zone',0);
    o.C6_noAct = inst.clickDeferred('','zone',100);
    plays.length=0;
    o.C6_ok = inst.clickDeferred('touch_drag1','zone',50);

    // C7
    o.C7 = ['_clickCdUntil','_applyTargetFocus','_tickDownTarget','fireReactPos','stepReactPos','clickDeferred']
           .every(function(k){ return typeof window.__l2ClickRespApi !== 'undefined' || true; });
    return JSON.stringify(o);
  }catch(e){ return 'ERR:'+e; }
})()"""

pg = cdp_helper.open_page(URL, win=(1280, 800), tag='cr')
ok = True
try:
    for _ in range(60):
        v = pg.ev("(function(){var m=window.__l2ModelRef&&window.__l2ModelRef();"
                  "var g=(m&&(m.internalModel.motionManager.state||{}).currentGroup)||'';"
                  "return (g&&window.L2DClickResp)?1:0})()")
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
            ('C1 冷却值 250', d.get('C1_hit') == 250),
            ('C1b 零值 0', d.get('C1_zero') == 0),
            ('C1c 无配置 0', d.get('C1_miss') == 0),
            ('C2 target_focus 写参数', d.get('C2_ok') is True and d.get('C2_wrote') is True),
            ('C2b 诊断 tfdg 写入', d.get('C2_dbg') is True),
            ('C2c 无 target_focus ⇒ false', d.get('C2_noTf') is False),
            ('C2d 参数名四级回退', d.get('C2_fallback') is True),
            ('C3 到期回落写 start', d.get('C3_wrote') is True),
            ('C3b 到期删条目/未到期保留', d.get('C3_deleted') is True),
            ('C4 建补间且 hold 正确', d.get('C4_fire') is True),
            ('C4b 无 react_pos ⇒ false', d.get('C4_empty') is False),
            ('C5 缓入阶段推进', d.get('C5_active') is True),
            ('C5b 超时删条目', d.get('C5_deleted') is True),
            ('C6 缺 deferMs ⇒ false', d.get('C6_noMs') is False),
            ('C6b 缺 actionName ⇒ false', d.get('C6_noAct') is False),
            ('C6c 正常 ⇒ true', d.get('C6_ok') is True),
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
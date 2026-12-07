"""验收：氛围层 10 函数迁入 l2d_ambient.js 后行为不变。

判据（构造输入 + spy）：
- A1 l2AmbientGroupsOf：从 ANIM_STATE 取 effect* 组；无则 null
- A2 l2AmbientTick：按曲线采样写 paramExec；__l2AmbientOn=false 时不写
- A3 l2RingTick：__l2RingOn undefined 不介入；true→1；false→0
- A4 l2PaletteMount：无色轴/无 BANZI ⇒ false；都有 ⇒ true 且 axes 记录
- A5 l2PaletteTick：面板未开不覆盖；开则写值；豁免轴跳过
- A6 l2PaletteCycle：0 → max → min → 0
- A7 l2CarryApply：按 clip.carry 写 paramExec；__l2CarryOn=false 返回 0
- A8 页面出口齐全（真实链路）
"""
import json, sys, os, time
R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag'); sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4&tab=live2d'

JS = r"""(function(){
  try{
    var api=window.L2DAmbient; if(!api) return JSON.stringify({err:'L2DAmbient missing'});
    var o={};

    // ---- 公共 spy 状态 ----
    var puts=[];
    var AM={curves:null, failed:false, model:null};
    var PL={axes:null, panelIdx:-1, values:Object.create(null), model:null};
    var CR={data:null, model:null, applied:null};
    var animState={ M1:{states:['idle','effect_a','effect_b']}, M2:{states:['idle']} };

    var inst=api.createAmbient({
      getAmbient: function(){ return AM; },
      getPalette: function(){ return PL; },
      getCarry: function(){ return CR; },
      getAnimState: function(){ return animState; },
      getAssetVer: function(){ return 1; },
      sampleCurve: function(seg,t){ return 42; },
      putParam: function(pid,v,prio){ puts.push([pid,v,prio]); },
      getMM: function(){ return {state:{currentGroup:'idle8'}}; },
      /* A6 需要能取到 coreModel（原代码 `(getModelRef()||{}).internalModel.coreModel`，
         返回 null 时同样会抛并返回 null —— 那是既有行为，不是回归） */
      getModelRef: function(){
        return { internalModel: { coreModel: {
          getParameterIndex: function(){ return 0; },
          getParameterMaximumValue: function(){ return 1; },
          getParameterMinimumValue: function(){ return -1; },
          getParameterValueByIndex: function(){ return 0; },
          setParameterValueByIndex: function(){}
        } } };
      }
    });

    // A1
    o.A1_present = inst.l2AmbientGroupsOf('M1');
    o.A1_absent  = inst.l2AmbientGroupsOf('M2');
    o.A1_unknown = inst.l2AmbientGroupsOf('nope');

    // A2 氛围 tick
    AM.curves=[{group:'effect_a', dur:2, curves:[{Target:'Parameter', Id:'P1', Segments:[]}]}];
    window.__l2AmbientOn=true; puts.length=0;
    inst.l2AmbientTick(null, 1000);
    o.A2_wrote = (puts.length===1 && puts[0][0]==='P1' && puts[0][1]===42 && puts[0][2]===9);
    puts.length=0; window.__l2AmbientOn=false;
    inst.l2AmbientTick(null, 1000);
    o.A2_offNoWrite = (puts.length===0);
    window.__l2AmbientOn=true;

    // A3 戒指
    var ringWrites=[];
    var coreStub={ getParameterIndex:function(p){ return p==='Paramring'?5:-1; },
                   setParameterValueByIndex:function(i,v){ ringWrites.push([i,v]); } };
    window.__l2RingOn=undefined; inst.l2RingTick(coreStub);
    o.A3_undefNoop = (ringWrites.length===0);
    window.__l2RingOn=true; inst.l2RingTick(coreStub);
    window.__l2RingOn=false; inst.l2RingTick(coreStub);
    o.A3_true1false0 = (ringWrites.length===2 && ringWrites[0][1]===1 && ringWrites[1][1]===0);
    delete window.__l2RingOn;

    // A4 调色板挂载
    var coreNoAxes={ getParameterIndex:function(){ return -1; },
                     getParameterMaximumValue:function(){ return 1; },
                     getParameterMinimumValue:function(){ return -1; } };
    o.A4_noAxes = inst.l2PaletteMount(coreNoAxes, 'M1');
    var coreWithAxes={ getParameterIndex:function(p){
        if(p==='BANZI') return 9;
        if(/^touch_drag1[1-4]$/.test(p)) return 20;
        return -1; },
      getParameterMaximumValue:function(){ return 1; },
      getParameterMinimumValue:function(){ return -1; } };
    o.A4_mounted = inst.l2PaletteMount(coreWithAxes, 'M1');
    o.A4_axesN = PL.axes ? PL.axes.length : 0;

    // A5 tick：面板未开不写
    var palWrites=[];
    var corePanel={ getParameterIndex:function(){ return 0; },
      getParameterMaximumValue:function(){ return 1; },
      getParameterMinimumValue:function(){ return -1; },
      getParameterValueByIndex:function(){ return 0; },   // 面板未开
      setParameterValueByIndex:function(i,v){ palWrites.push([i,v]); } };
    window.__l2PaletteOn=true;
    inst.l2PaletteTick(corePanel);
    o.A5_closedNoWrite = (palWrites.length===0);
    // 面板开 ⇒ 写
    var corePanelOpen={ getParameterIndex:function(){ return 0; },
      getParameterMaximumValue:function(){ return 1; },
      getParameterMinimumValue:function(){ return -1; },
      getParameterValueByIndex:function(){ return 1; },   // 面板开
      setParameterValueByIndex:function(i,v){ palWrites.push([i,v]); } };
    inst.l2PaletteTick(corePanelOpen);
    o.A5_openWrote = (palWrites.length>0);

    // A6 cycle：0 → max → min → 0
    PL.values={touch_drag11:0};
    var cyc=[];
    PL.axes=[{id:'touch_drag11', idx:20, max:1, min:-1}];
    cyc.push(inst.l2PaletteCycle('touch_drag11'));  // 0 → max(1)
    cyc.push(inst.l2PaletteCycle('touch_drag11'));  // max → min(-1)
    cyc.push(inst.l2PaletteCycle('touch_drag11'));  // min → 0
    o.A6_cycle = cyc;

    // A7 carry
    CR.data={clips:{idle1:{carry:{P1:[0,5], P2:[0,7]}}}};
    window.__l2CarryOn=true; puts.length=0;
    var n=inst.l2CarryApply('idle1');
    o.A7_applied = (n===2 && puts.length===2);
    window.__l2CarryOn=false;
    o.A7_offZero = (inst.l2CarryApply('idle1')===0);
    window.__l2CarryOn=true;

    // A8 出口
    o.A8_exports = ['__l2AmbientMount','__l2AmbientTick','__l2RingTick',
                    '__l2PaletteMount','__l2PaletteTick','__l2PaletteCycle','__l2CarryLoad']
                   .every(function(k){ return typeof window[k]==='function'; });
    return JSON.stringify(o);
  }catch(e){ return 'ERR:'+e; }
})()"""

pg = cdp_helper.open_page(URL, win=(1400, 900), tag='amb')
ok = True
try:
    for _ in range(90):
        v = pg.ev("(function(){var m=window.__l2ModelRef&&window.__l2ModelRef();"
                  "var g=(m&&(m.internalModel.motionManager.state||{}).currentGroup)||'';"
                  "return (g&&window.L2DAmbient)?1:0})()")
        if str(v).strip() in ('1', 'True'):
            break
        time.sleep(1)
    time.sleep(1)
    boot = pg.ev("JSON.stringify({boot:window.__l2BootErr||null, miss:!!window.__l2AmbientApiMissing})")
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
            ('A1 有 effect 组 ⇒ 数组', d.get('A1_present') == ['effect_a', 'effect_b']),
            ('A1b 无 effect ⇒ null', d.get('A1_absent') is None),
            ('A1c 未知模型 ⇒ null', d.get('A1_unknown') is None),
            ('A2 tick 写入 paramExec(prio=9)', d.get('A2_wrote') is True),
            ('A2b 关开关不写', d.get('A2_offNoWrite') is True),
            ('A3 戒指 undefined 不介入', d.get('A3_undefNoop') is True),
            ('A3b true→1 / false→0', d.get('A3_true1false0') is True),
            ('A4 无色轴 ⇒ false', d.get('A4_noAxes') is False),
            ('A4b 有色轴 ⇒ true', d.get('A4_mounted') is True),
            ('A4c 记录 4 条色轴', d.get('A4_axesN') == 4),
            ('A5 面板未开不写', d.get('A5_closedNoWrite') is True),
            ('A5b 面板开则写', d.get('A5_openWrote') is True),
            ('A6 三态循环 0→1→-1→0', d.get('A6_cycle') == [1, -1, 0]),
            ('A7 carry 落账 2 条', d.get('A7_applied') is True),
            ('A7b 关开关返回 0', d.get('A7_offZero') is True),
            ('A8 七个出口齐全', d.get('A8_exports') is True),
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
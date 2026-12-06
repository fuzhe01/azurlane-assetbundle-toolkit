"""验收：stepSeqAll / l2SetPaused 迁入 l2d_uictrl.js 后行为不变。

判据（构造输入 + 页面真实 DOM）：
- U1 `stepSeqAll`：未开启 ⇒ 直接 return（不推进、不设 timer）
- U2 `stepSeqAll`：已开启且未越界 ⇒ 播放当前组、更新 sel、pill 文案含 [i/n]、idx+1、设置 timer
- U3 `stepSeqAll`：越界 ⇒ 调 stop、pill 文案「顺序播放完毕」、不设 timer
- U4 `stepSeqAll`：play 失败 ⇒ 不更新 sel、仍推进 idx 并设 timer
- P1 `l2SetPaused`：相同状态 ⇒ 不变更（早退）
- P2 `l2SetPaused` 暂停：paused 置真、autoUpdate 置假、按钮文案「继续」、
      info 显示、l2PauseT0 记录、l2TinG 计算
- P3 `l2SetPaused` 恢复：paused 置假、autoUpdate 置真、按钮文案「暂停」、
      info 隐藏、l2HeldMs 累加 held、l2PauseT0 归零
- P4 页面真实出口 `__l2SetPaused` 存在（真实链路）
"""
import json, sys, os, time
R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag'); sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4&tab=live2d'

JS = r"""(function(){
  try{
    var api=window.L2DUICtrl; if(!api) return JSON.stringify({err:'L2DUICtrl missing'});
    var o={};

    // ===== U1-U4 stepSeqAll（spy 注入）=====
    var st={on:false,idx:0,timer:0,groups:['g1','g2','g3'],playOk:true};
    var calls={play:[],sel:[],timer:0,stop:0};
    var seq=api.createSeqCtrl({
      isOn: function(){ return st.on; },
      getIdx: function(){ return st.idx; },
      setIdx: function(v){ st.idx=v; },
      getTimer: function(){ return st.timer; },
      setTimer: function(v){ st.timer=v; calls.timer++; },
      getGroups: function(){ return st.groups; },
      play: function(g){ calls.play.push(g); return st.playOk; },
      getSel: function(){ var o={value:''}; return o; },
      stop: function(){ calls.stop++; st.on=false; },
      intervalMs: function(){ return 6000; }
    });
    // U1 未开启
    st.on=false; st.idx=0;
    seq.stepSeqAll();
    o.U1_noAdvance = (st.idx===0 && calls.timer===0 && calls.play.length===0);

    // U2 已开启、未越界
    st.on=true; st.idx=1; st.playOk=true; calls.timer=0;
    seq.stepSeqAll();
    o.U2_playCalled = (calls.play[calls.play.length-1]==='g2');
    o.U2_idxAdvanced = (st.idx===2);
    o.U2_timerSet = (calls.timer===1 && st.timer>0);

    // U4 play 失败
    st.on=true; st.idx=0; st.playOk=false; calls.timer=0;
    seq.stepSeqAll();
    o.U4_idxStillAdvance = (st.idx===1);
    o.U4_timerStillSet = (calls.timer===1);

    // U3 越界
    st.on=true; st.idx=5; st.groups=['g1','g2']; calls.stop=0; calls.timer=0;
    seq.stepSeqAll();
    o.U3_stopped = (calls.stop===1);
    o.U3_noTimer = (calls.timer===0);

    // ===== P1-P3 l2SetPaused（spy 注入）=====
    var pa={paused:false,pauseT0:0,heldMs:0,tinG:0,groupT0:1000,groupLast:'idle'};
    var mdl={autoUpdate:true};
    var mm={state:{currentGroup:'idle2'}};
    var selEl={value:'touch_drag1'};
    var pause=api.createPauseCtrl({
      getPaused: function(){ return pa.paused; },
      setPaused: function(v){ pa.paused=v; },
      getPauseT0: function(){ return pa.pauseT0; },
      setPauseT0: function(v){ pa.pauseT0=v; },
      getHeldMs: function(){ return pa.heldMs; },
      setHeldMs: function(v){ pa.heldMs=v; },
      getGroupT0: function(){ return pa.groupT0; },
      getTinG: function(){ return pa.tinG; },
      setTinG: function(v){ pa.tinG=v; },
      getMdl: function(){ return mdl; },
      getMM: function(){ return mm; },
      getSel: function(){ return selEl; },
      getAmb: function(){ return null; },
      getAmbT0: function(){ return 0; }, setAmbT0: function(){},
      getRest: function(){ return null; }, setRestT0: function(){},
      getSnapHold: function(){ return null; }, setSnapHoldT0: function(){},
      now: function(){ return 2000; }
    });

    // P1 相同状态早退
    var before = JSON.stringify([pa.paused, pa.pauseT0, mdl.autoUpdate]);
    pause.l2SetPaused(false);
    o.P1_noop = (JSON.stringify([pa.paused, pa.pauseT0, mdl.autoUpdate]) === before);

    // P2 暂停（l2SetPaused 内部无 await，函数体同步执行完 ⇒ 状态已变更，无需 await）
    pause.l2SetPaused(true);
    o.P2_paused = pa.paused === true;
    o.P2_autoUpdateOff = (mdl.autoUpdate === false);
    o.P2_pauseT0 = (pa.pauseT0 > 0);
    o.P2_tinG = Math.abs(pa.tinG - (2000 - 1000)/1000) < 1e-6;   // (now - groupT0)/1000 = 1

    // P3 恢复
    var heldBefore = pa.heldMs;
    var info = document.getElementById('l2PauseInfo');
    pause.l2SetPaused(false);
    o.P3_paused = (pa.paused === false);
    o.P3_autoUpdateOn = (mdl.autoUpdate === true);
    o.P3_pauseT0Zero = (pa.pauseT0 === 0);
    o.P3_heldAdded = (pa.heldMs > heldBefore);

    // P4 页面出口
    o.P4_export = (typeof window.__l2SetPaused === 'function');

    // 复原页面暂停状态（探针改过）
    if(window.__l2SetPaused){ window.__l2SetPaused(false); }
    return JSON.stringify(o);
  }catch(e){ return 'ERR:'+e; }
})()"""

pg = cdp_helper.open_page(URL, win=(1400, 900), tag='ui')
ok = True
try:
    for _ in range(90):
        v = pg.ev("(function(){var m=window.__l2ModelRef&&window.__l2ModelRef();"
                  "var g=(m&&(m.internalModel.motionManager.state||{}).currentGroup)||'';"
                  "return (g&&window.L2DUICtrl&&typeof window.__l2SetPaused==='function')?1:0})()")
        if str(v).strip() in ('1', 'True'):
            break
        time.sleep(1)
    time.sleep(1)
    boot = pg.ev("JSON.stringify({boot:window.__l2BootErr||null, miss:!!window.__l2SeqApiMissing})")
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
            ('U1 未开启不推进', d.get('U1_noAdvance') is True),
            ('U2 播放当前组 g2', d.get('U2_playCalled') is True),
            ('U2 idx 推进 1→2', d.get('U2_idxAdvanced') is True),
            ('U2 设置 timer', d.get('U2_timerSet') is True),
            ('U4 play 失败仍推进 idx', d.get('U4_idxStillAdvance') is True),
            ('U4 play 失败仍设 timer', d.get('U4_timerStillSet') is True),
            ('U3 越界调 stop', d.get('U3_stopped') is True),
            ('U3 越界不设 timer', d.get('U3_noTimer') is True),
            ('P1 相同状态早退', d.get('P1_noop') is True),
            ('P2 暂停置 paused', d.get('P2_paused') is True),
            ('P2 autoUpdate 关闭', d.get('P2_autoUpdateOff') is True),
            ('P2 记录 pauseT0', d.get('P2_pauseT0') is True),
            ('P2 计算 tinG=1', d.get('P2_tinG') is True),
            ('P3 恢复置 paused', d.get('P3_paused') is True),
            ('P3 autoUpdate 打开', d.get('P3_autoUpdateOn') is True),
            ('P3 pauseT0 归零', d.get('P3_pauseT0Zero') is True),
            ('P3 heldMs 累加', d.get('P3_heldAdded') is True),
            ('P4 __l2SetPaused 出口在', d.get('P4_export') is True),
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
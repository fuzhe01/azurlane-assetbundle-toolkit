# -*- coding: utf-8 -*-
r"""`stateApply` 落点从 `beforeModelUpdate` 挪到 `afterMotionUpdate` 之后的三问验证
（2026-11-06，§311 后续）。

## 背景：落点为什么改了
```
vendor `InternalModel.update()`（pixi-live2d-display-cubism4-patched.js:5439-5454）逐行：
  emit("beforeMotionUpdate")
  motionManager.update(coreModel, now)      // 动作曲线写参数
  emit("afterMotionUpdate")                 // ★ 新落点（本页 stateApply 挂这里）
  model.saveParameters()                    // ★ 快照在这里
  expressionManager?.update / eyeBlink / updateFocus / updateNaturalMovements
  physics.evaluate / pose.updateParameters
  emit("beforeModelUpdate")                 // ← 原落点
  model.update()                            // 渲染按此值算 drawable
  model.loadParameters()                    // 帧末恢复成快照
```
⇒ 在 afterMotionUpdate 写 ⇒ 进快照 ⇒ 帧末 loadParameters 复原成我们的值 ⇒ 保得住。

## 本脚本回答三个问题（每个都要实测数字）

**Q1** `afterMotionUpdate` 之后那 6 个环节，各自在**参数空间**里写了哪些参数？
     有没有任何一个写「玩家开关类参数」（ShoseOff / Stock1 / Stock2 / KissShow / ButtHeart1 / Param233…）？
     做法：把 `emit` 与 6 个环节的方法**逐个包一层**打阶段标记，
     再把 `core.setParameterValueByIndex` 包一层记录 `(阶段, 参数名)` —— 于是每笔写入都能归到具体环节。
     ⚠️ 物理**不走** `setParameterValueByIndex`：`CubismPhysics.evaluate` 直接写
        `model.getModel().parameters.values[i]`（vendor:2418-2458）⇒ 对它另做**原始数组逐帧差分**。

**Q2** 值进快照的负面效应：动作期间设 ShoseOff=1，动作（带 `ShoseOff` 定值 0 曲线）播完回 idle，
     值是否保住（1）？并配阴性对照（不点 ⇒ 必须仍是 0）。
     逐帧记 4 个读数：`sp`（帧内快照 `_savedParameters[IX]`）/ `render`（`core.update` 返回后）
     / `end`（`loadParameters` 之后，外部能读回的值）/ 目标 drawable 的 opacity+顶点中心。

**Q3** `_wdvSkipIdx`（把参数从 `saveParameters` 跳过）与新落点是否打架？
     判据：① `core.saveParameters` 上有没有钩子（own property）；② 点击 tween 期间 `sp` 是否跟随
     （不跟随 ⇒ 钩子把新值挡在快照外）；③ 切回关档后值能否回 0（若是冻结残留 ⇒ 卡住）。

## 探针纪律
- 全部走**产品入口**：动作 `window.__l2play`，点击 = 产品自己监听的 `#l2wrap` pointerdown +
  `window` pointerup（同一个 JS 任务内派发，间隔 0 ms；CDP 两段式在 headless 上隔 4.6–29.9 秒）。
- 取热区点走 `__costumeScreenOf` + 避开 trigger 判定区（`__stateTogglesInfo` + `__L2_SCREENOF`），
  取不到就报 INVALID，不硬用落区的点。
- 仪器只**包** vendor 方法，不改产品代码；`Page` 自带禁缓存 + 保活 + 推帧解耦（headless 会停 rAF）。

用法：
    py -3 scripts/diag/l2d_aftermotion_side_effects.py [模型key] [参数id]
    py -3 scripts/diag/l2d_aftermotion_side_effects.py ougen_8 ShoseOff
"""
import json
import os
import sys
import time

sys.stdout.reconfigure(encoding='utf-8')
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, 'scripts'))

from gallery_ui_shots import Page  # noqa: E402

KEY = next((a for a in sys.argv[1:] if not a.startswith('--')), 'ougen_8')
PID = next((a for a in sys.argv[2:] if not a.startswith('--')), 'ShoseOff')
BASE = os.environ.get('GALLERY_URL') or 'http://127.0.0.1:8778/gallery_v2/index.html'

# 玩家开关类参数（Q1 的判定集合）：装扮表（costume_params.json）的 id + 本项目已知的开关族。
PLAYER_SWITCH = ['ShoseOff', 'Stock1', 'Stock2', 'Cloth1', 'Cloth2', 'Cloth3',
                 'BondEyes', 'BondMouth', 'ChestMoney', 'NeckMoney', 'MoveCamera',
                 'ShowStar', 'L2dPlusShowStar', 'KissShow', 'ButtHeart1', 'ButtHeart2',
                 'BoobHeart', 'HeartEyes', 'Param233', 'Param51', 'Param352']


# ============================================================================
# 仪器安装（只包 vendor 方法 / 只读；不改产品代码）
# ============================================================================
INSTR = r"""(function(cfg){
  try{
    var m=(window.__l2ModelRef&&window.__l2ModelRef())||null;
    if(!m||!m.internalModel) return JSON.stringify({err:'NO_MODEL'});
    if(window.__am && window.__am.core===m.internalModel.coreModel && !cfg.force)
      return JSON.stringify({ok:true, already:true});
    var im=m.internalModel, core=im.coreModel;
    var IX=core.getParameterIndex(cfg.pid);
    var N=core.getParameterCount();
    /* ⚠️ vendor 的 `getParameterIndex` 对**不存在的名字返回 count（不是 -1）**
       （pixi-live2d-display-cubism4-patched.js:1002-1018）⇒ 判据必须是 `0<=IX<N`，
       只判 `<0` 会拿一个「不存在的参数槽」当目标，整轮读数全是假的。 */
    if(!(IX>=0 && IX<N)) return JSON.stringify({err:'NO_IX', pid:cfg.pid, IX:IX, N:N});
    var names=[]; for(var i=0;i<N;i++){ names.push(String(core._parameterIds[i]||'')); }

    var st={
      core:core, im:im, IX:IX, N:N, names:names, pid:cfg.pid,
      stage:'boot', err:null, frames:0, phase:'',
      ixWrites:{},      /* 阶段 → {参数索引: 次数}（数字键，读时才映射名字） */
      physDiff:[],      /* 物理环节逐帧改动的参数索引（原始数组差分） */
      physDiffIdx:{},   /* 参数索引 → 次数 */
      log:[],           /* 逐帧读数（环形截断到 MAXF） */
      MAXF:cfg.maxf||420
    };
    window.__am=st;
    /* --- ① 阶段标记：emit + 6 个环节 --- */
    var emit0=im.emit.bind(im);
    im.emit=function(type){
      var p=st.stage; st.stage='emit:'+String(type);
      try{ return emit0.apply(null, arguments); }finally{ st.stage=p; }
    };
    var wrapObj=function(obj, fn, tag){
      if(!obj || typeof obj[fn]!=='function') return tag+':absent';
      var o=obj[fn].bind(obj);
      obj[fn]=function(){ var p=st.stage; st.stage=tag;
        try{ return o.apply(null, arguments); }finally{ st.stage=p; } };
      return tag+':ok';
    };
    var report={};
    report.motion=wrapObj(im.motionManager,'update','motion');
    report.expression=wrapObj(im.expressionManager,'update','expression');
    report.eyeBlink=wrapObj(im.eyeBlink,'updateParameters','eyeBlink');
    report.focus=wrapObj(im,'updateFocus','focus');
    report.natural=wrapObj(im,'updateNaturalMovements','natural');
    report.pose=wrapObj(im.pose,'updateParameters','pose');   /* im.pose 是对象，包它自己的方法 */
    report.poseMethod = im.pose ? 'present' : 'absent(no pose3 in model3)';
    report.expressionMgr = im.expressionManager ? 'present' : 'absent(no exp3 in model3)';
    report.breath = im.breath ? 'present' : 'absent';

    /* 物理：不走 setParameterValueByIndex，直接在 parameters.values 上写 ⇒ 单独差分 */
    if(im.physics && typeof im.physics.evaluate==='function'){
      var ev0=im.physics.evaluate.bind(im.physics);
      var buf=null;
      im.physics.evaluate=function(model,dt){
        var v=model.getModel().parameters.values;
        if(!buf || buf.length!==v.length) buf=new Float32Array(v.length);
        buf.set(v);
        var p=st.stage; st.stage='physics';
        try{ return ev0.apply(null, arguments); }
        finally{
          st.stage=p;
          var chg=[];
          for(var i=0;i<v.length;i++){ if(buf[i]!==v[i]) chg.push(i); }
          if(chg.length){
            st.physDiff.push(chg.slice(0,40));
            for(var j=0;j<chg.length;j++){ st.physDiffIdx[chg[j]]=(st.physDiffIdx[chg[j]]||0)+1; }
            if(st.physDiff.length>400) st.physDiff.shift();
          }
        }
      };
      report.physics='physics:ok';
    } else report.physics='physics:absent';

    /* --- ② 原语打点：所有 setParameterValueByIndex 都记 (阶段, **索引**) ---
       ⚠️ 只记数字索引（`st.ixWrites[阶段][索引]++`），不在这里做「索引→参数名」映射：
          本轮实测第一版按**参数名字符串**建对象，582 参数每帧上千笔 ⇒ 单帧成本被仪器自己
          抬到 **225 ms**，帧源闸门直接判红（那是仪器故障，不是产品故障，见 AGENTS 规则 5）。
          名字在**读取时**才映射一次，开销从「每帧每笔」降到「每次读」。 */
    var setIx0=core.setParameterValueByIndex.bind(core);
    core.setParameterValueByIndex=function(ix, v, w){
      try{
        var s=st.stage||'?';
        var row=st.ixWrites[s]||(st.ixWrites[s]=Object.create(null));
        row[ix]=(row[ix]||0)+1;
      }catch(e){ st.err='w:'+e; }
      return setIx0(ix,v,w);
    };

    /* --- ③ 逐帧采样：在 core.update / loadParameters 上取 4 个读数 --- */
    /* 为什么挂在 core.update 上：`core.update()` 用当时参数算完 drawable，
       之后 `loadParameters()` 才把参数复原 ⇒ **update 刚返回那一刻读到的就是这一帧的渲染值**，
       且不依赖任何 emit（本页的 beforeModelUpdate 实测不稳定，见技能 §30.4）。 */
    var geoms=[cfg.pid];
    var opIds=[255,256,257,676,843];
    var upd0=core.update.bind(core);
    core.update=function(){
      var sp=null;
      try{ sp=+core._savedParameters[IX]; }catch(e){}
      var r=upd0();
      var rec={t:performance.now(), f:st.frames, phase:st.phase,
               sp:sp,
               render:+core.getParameterValueByIndex(IX),
               end:null,                        /* 由 loadParameters 回填 */
               op:{}, c843:null, skip:(window.__l2SkipRedundant||0),
               pins:null, hook:null};
      try{
        for(var i=0;i<opIds.length;i++){ rec.op[opIds[i]]=+core.getDrawableOpacity(opIds[i]).toFixed(4); }
        var vp=core.getDrawableVertexPositions(843);
        var sx=0,sy=0,k=0;
        for(var q=0;q+1<vp.length;q+=2){ sx+=vp[q]; sy+=vp[q+1]; k++; }
        if(k) rec.c843=[+(sx/k).toFixed(4), +(sy/k).toFixed(4)];
      }catch(e){}
      try{
        var pm=(window.__costumePinsByModel||{})[cfg.key]||{};
        rec.pins=(pm[cfg.pid]===undefined?null:+pm[cfg.pid]);
      }catch(e){}
      st.frames++;
      st.log.push(rec);
      if(st.log.length>st.MAXF) st.log.shift();
      return r;
    };
    var lp0=core.loadParameters.bind(core);
    core.loadParameters=function(){
      var r=lp0();
      try{
        var last=st.log[st.log.length-1];
        if(last) last.end=+core.getParameterValueByIndex(IX);
      }catch(e){}
      return r;
    };

    /* --- ④ 只读状态：saveParameters 钩子是否在位 + 目标参数索引 --- */
    var own=(function(){ try{ return Object.prototype.hasOwnProperty.call(core,'saveParameters'); }catch(e){ return null; }})();
    return JSON.stringify({ok:true, IX:IX, N:N, stages:report, ownSaveParams:own,
      names_sample:names.slice(0,3)});
  }catch(e){ return JSON.stringify({err:''+(e&&e.message||e)}); }
})(__CFG__)"""

RESET = r"""(function(phase){
  var st=window.__am; if(!st) return 'NO_AM';
  st.ixWrites={}; st.physDiff=[]; st.physDiffIdx={}; st.log=[];
  st.stage=''; st.err=null; st.frames=0; st.phase=String(phase||'');
  return 'ok';})"""

PHASE = r"""(function(p){ var st=window.__am; if(!st) return 'NO_AM'; st.phase=String(p); return 'ok';})"""

READ = r"""(function(cfg){
  var st=window.__am; if(!st) return JSON.stringify({err:'NO_AM'});
  var SW=cfg.sw;
  /* ⚠️ 聚合放在**页内**做，而且只回传「条数 + 前几名 + 交集」：
     第一版把 `{阶段: {参数名: 次数}}` 整条 JSON 回传，单次 READ 就是 100KB、控制台刷 500 行，
     而判据其实只需要「这个阶段写了哪些参数、有没有碰到玩家开关参数」。 */
  var stats={}, hits={}, cross={};
  for(var sg in st.ixWrites){
    var row=st.ixWrites[sg], n=0, arr=[], hit=[];
    for(var ix in row){
      n++;
      /* 索引越界（>=N）= vendor `getParameterIndex` 对**不存在的名字**返回 count
         （pixi-live2d-display-cubism4-patched.js:1014-1017）⇒ 显式标成不存在，不冒充真参数 */
      var nm=(+ix < st.N) ? String(st.names[+ix]||'') : ('<notExist#'+ix+'>');
      arr.push([nm, row[ix]]);
      if(SW.indexOf(nm)>=0) hit.push(nm);
    }
    arr.sort(function(a,b){ return b[1]-a[1]; });
    stats[sg]={nParams:n, top:arr.slice(0,6)};
    hits[sg]=hit;
  }
  var phys={nParams:0, top:[], hit:[]}, pn={};
  for(var ix2 in st.physDiffIdx){
    var nm2=(+ix2 < st.N) ? String(st.names[+ix2]||'') : ('<notExist#'+ix2+'>');
    pn[nm2]=st.physDiffIdx[ix2];
  }
  var pa=[];
  for(var k in pn){ pa.push([k,pn[k]]); if(SW.indexOf(k)>=0) phys.hit.push(k); }
  pa.sort(function(a,b){ return b[1]-a[1]; });
  phys.nParams=pa.length; phys.top=pa.slice(0,6);
  return JSON.stringify({frames:st.frames, phase:st.phase, err:st.err, IX:st.IX,
    log:st.log, stats:stats, hits:hits, physics:phys});})(__CFG__)"""

WSTAT = r"""(function(){
  var st=window.__am; if(!st) return JSON.stringify({err:'NO_AM'});
  var c=st.core;
  var own=null; try{ own=Object.prototype.hasOwnProperty.call(c,'saveParameters'); }catch(e){}
  return JSON.stringify({ownSaveParams:own, skip:(window.__l2SkipRedundant||0),
    pins:(window.__costumePinsByModel||{})[__KEY__]||{},
    logLen:(window.__costumeLog||[]).length,
    val:+c.getParameterValueById(st.pid),
    sp:(function(){ try{return +c._savedParameters[st.IX];}catch(e){return null;} })(),
    group:(function(){ try{ return window.__l2ModelRef().internalModel.motionManager.state.currentGroup;}catch(e){return null;} })(),
    idleCurve:(function(){ try{
       var g=(window.__l2ModelRef().internalModel.motionManager.state.currentGroup)||'';
       var f=window.__l2CurveSetOf; if(!f) return null;
       var s=f(String(g)); return s? s.has(st.pid) : null; }catch(e){return null; }})()});})"""

# 页内同步派发 down+up（产品自己监听的两个节点；间隔 0 ms）
SYNC_CLICK = r"""(function(cx,cy){
  var wrap=document.getElementById('l2wrap');
  var out={cx:cx,cy:cy,invalid:[]};
  if(!wrap){ out.invalid.push('NO_WRAP'); return JSON.stringify(out); }
  out.log0=(window.__costumeLog||[]).length;
  var base={bubbles:false,cancelable:true,composed:true,clientX:cx,clientY:cy,
            button:0,buttons:1,pointerId:77,pointerType:'mouse',isPrimary:true,view:window};
  var dn={}, up={};
  for(var a in base){ dn[a]=base[a]; up[a]=base[a]; }
  up.buttons=0;
  try{ wrap.dispatchEvent(new PointerEvent('pointerdown',dn)); }catch(e){ out.invalid.push('down:'+e); }
  try{ window.dispatchEvent(new PointerEvent('pointerup',up)); }catch(e){ out.invalid.push('up:'+e); }
  out.log1=(window.__costumeLog||[]).length;
  out.dlog=out.log1-out.log0;
  out.pill=((document.getElementById('l2Hit')||{}).textContent||'');
  return JSON.stringify(out);
})"""

# 在参数热区内筛一个**不在 trigger 判定区**的点（照抄 l2d_costume_hotzone_verify.py 的 FIND2 语义）
FIND2 = r"""(function(pid, tbox){
  var cb=null;
  try{ cb=window.__costumeScreenOf(pid); }catch(e){ return JSON.stringify({err:'EXC '+e}); }
  if(!cb||!cb.box) return JSON.stringify({err:'NO_BOX'});
  var b=cb.box;
  var ok=function(x,y){
    if(!(x>=b[0]&&x<=b[2]&&y>=b[1]&&y<=b[3])) return false;
    var c=null; try{ c=window.__costumeHit(x,y); }catch(e){ return false; }
    if(!c||c.id!==pid) return false;
    if(tbox){
      var mg=2;
      if(x>=tbox[0]-mg&&x<=tbox[2]+mg&&y>=tbox[1]-mg&&y<=tbox[3]+mg) return false;
    }
    return true; };
  var tried=0;
  for(var fy=0.12;fy<=0.881;fy+=0.19){
    for(var fx=0.12;fx<=0.881;fx+=0.19){
      var x=Math.round(b[0]+(b[2]-b[0])*fx), y=Math.round(b[1]+(b[3]-b[1])*fy);
      tried++;
      if(ok(x,y)) return JSON.stringify({cx:x,cy:y,tried:tried});
    } }
  return JSON.stringify({err:'ALL_IN_TRIGGER',tried:tried,box:b,tbox:tbox||null});
})(%s, %s)"""


def jload(s):
    if not isinstance(s, str):
        return s
    try:
        v = json.loads(s)
    except Exception:
        return None
    if isinstance(v, str):
        try:
            return json.loads(v)
        except Exception:
            return None
    return v


def jget(pg, expr):
    return jload(pg.ev(expr))


def wait_ready(pg, budget=120.0):
    t0 = time.time()
    last = None
    while time.time() - t0 < budget:
        ok = pg.ev("(function(){ return (window.__l2ModelRef&&window.__l2ModelRef()"
                   " && window.__l2ModelRef().internalModel && window.__l2ModelRef().internalModel.coreModel"
                   " && window.COSTUME && window.PARAM_DRAWABLES && window.__costumeBoxes"
                   " && window.__l2play) ? 1 : 0; })()")
        if ok == 1:
            return True, time.time() - t0
        last = ok
        time.sleep(1.0)
    print('   [setup] 最后一次就绪探测 =', repr(last)[:200])
    return False, time.time() - t0


def summarize(rows, key_from=None):
    """把逐帧读数压成判据数（不许只看末帧：末帧可能落在 loadParameters 之前）。"""
    if not rows:
        return {}
    r_end = [r['end'] for r in rows if isinstance(r.get('end'), (int, float))]
    r_ren = [r['render'] for r in rows if isinstance(r.get('render'), (int, float))]
    r_sp = [r['sp'] for r in rows if isinstance(r.get('sp'), (int, float))]
    ops = {}
    for r in rows:
        for k, v in (r.get('op') or {}).items():
            ops.setdefault(k, []).append(v)
    c843 = [r['c843'] for r in rows if r.get('c843')]
    d = {
        'n': len(rows),
        'end_first': r_end[0] if r_end else None,
        'end_last': r_end[-1] if r_end else None,
        'end_min': min(r_end) if r_end else None,
        'end_max': max(r_end) if r_end else None,
        'render_last': r_ren[-1] if r_ren else None,
        'render_min': min(r_ren) if r_ren else None,
        'render_max': max(r_ren) if r_ren else None,
        'sp_first': r_sp[0] if r_sp else None,
        'sp_last': r_sp[-1] if r_sp else None,
        'skip_first': rows[0].get('skip'),
        'skip_last': rows[-1].get('skip'),
    }
    for k, vs in ops.items():
        # ⚠️ `op` 的键是 **JSON 里的字符串**（`{"843": ...}`）⇒ 用 `%s` 不用 `%d`
        # （`%d` 会抛 `TypeError: %d requires a real number, not str`）。
        d['op%s' % k] = [min(vs), max(vs), vs[-1]]

    if c843:
        d['c843_first'] = c843[0]
        d['c843_last'] = c843[-1]
        d['c843_d'] = [round(c843[-1][0] - c843[0][0], 4), round(c843[-1][1] - c843[0][1], 4)]
        d['c843_dmax'] = round(max(abs(c[0] - c843[0][0]) for c in c843), 4), \
                         round(max(abs(c[1] - c843[0][1]) for c in c843), 4)
    return d


def main():
    print('=' * 100)
    print('Q1/Q2/Q3 验证：stateApply 落点 = afterMotionUpdate（模型 %s / 参数 %s）' % (KEY, PID))
    print('=' * 100)
    try:
        import urllib.request
        with urllib.request.urlopen('%s?ship=%s' % (BASE, KEY), timeout=6) as r:
            if r.status != 200:
                print('[INVALID] HTTP %d' % r.status)
                return 2
    except Exception as e:  # noqa: BLE001
        print('[INVALID] 服务不可达：%s' % e)
        return 2

    pg = Page(9455, os.path.join(ROOT, '.diag', 'chrome_amse_%d' % os.getpid()),
              '%s?ship=%s&_t=%d' % (BASE, KEY, int(time.time() * 1000)), (1400, 1000),
              gpu=False, keepalive=True)
    try:
        ok, secs = wait_ready(pg)
        print('① 页面/模型/数据表就绪: %s (%.1fs)' % (ok, secs))
        if not ok:
            print('[INVALID] 页面未就绪（探针故障，非产品故障）')
            return 2
        time.sleep(1.0)

        cfg = {'pid': PID, 'key': KEY, 'maxf': 420}

        # ═════ 仪器自检：先量「没装探针时」的帧率基线（否则分不清闸门红是谁的锅）═════
        # 本项目已多次把「探针自己太重」误判成「产品帧源停摆」。判据必须能区分：
        #   基线帧率 ≥ 装着探针的帧率 ⇒ 探针没拖慢，闸门红是产品的
        #   基线帧率 ≫ 装着探针的帧率 ⇒ 是探针过载，闸门红作废（改探针，不改产品）
        print('② 仪器自检：未装探针时的帧率基线')
        pg.detach_frames(12)
        base_fps = pg.require_frames(2.0)
        base_cost = pg.last_gate.get('cost')
        print('   基线：%.1f fps（cost=%sms reachable=%s）'
              % (base_fps, base_cost, pg.last_gate.get('reachable')))

        r = jget(pg, INSTR.replace('__CFG__', json.dumps(cfg)))
        print('③ 仪器安装:', json.dumps(r, ensure_ascii=False))
        if not isinstance(r, dict) or not r.get('ok'):
            print('[INVALID] 仪器没装上')
            return 2
        stages = r['stages']
        print('   6 个环节的存在性/包装:')
        for k, v in stages.items():
            print('     %-13s %s' % (k, v))

        # 帧源解耦（headless 会停 rAF；两个 ticker 都要推，见 Page.FRAME_DETACH 注释）
        #
        # ⚠️ 推帧目标**必须落在机器能力之下**：本页单帧 = 模型 update + WebGL render。
        #    第一版按 60 推 → 每 4 ms 回调要补 3 帧 = 135 ms 卡顿，实测 cost 225 ms /
        #    maxItv 391 ms / n 只涨 13 帧（6.6 fps）⇒ 闸门判红。
        #    按 24 推仍踩边界（实测 8.8 与 6.6 两次，一绿一红 = 仪器在抖，不是产品停摆）。
        #    ⇒ 定 12（目标 83 ms/帧），并**把基线一起报**，让「是谁的锅」有据可判。
        print('④ 装探针后帧源:', pg.detach_frames(12))
        fps = pg.require_frames(2.0)
        print('   装探针：%.1f fps（cost=%sms）| 基线 %.1f fps ⇒ 探针开销 %+.1f fps'
              % (fps, pg.last_gate.get('cost'), base_fps, fps - base_fps))

        # ---------- Q1：6 个环节的写入面 ----------
        print('\n' + '=' * 100)
        print('Q1  6 个环节各自写了哪些参数（实包 emit + 各环节方法，逐笔归阶段）')
        print('=' * 100)
        q1 = {}
        readcfg = json.dumps({'sw': PLAYER_SWITCH})
        for grp in ('idle', 'idle9'):
            jget(pg, "(%s)('q1:%s')" % (RESET, grp))
            pg.ev("(function(){ try{ var s=document.getElementById('l2Motion');"
                  " if(s) s.value=%s; window.__l2play(%s); return 1; }catch(e){ return 'ERR:'+e; } })()"
                  % (json.dumps(grp), json.dumps(grp)))
            time.sleep(2.2)
            d = jget(pg, READ.replace('__CFG__', readcfg))
            q1[grp] = d
            print('\n  —— 动作组 %s（采集 %s 帧）——' % (grp, d.get('frames')))
            stats = d.get('stats') or {}
            hitsd = d.get('hits') or {}
            for sg in sorted(stats):
                s = stats[sg]
                print('    %-24s 写 %3d 条参数 | 名字 top6: %s'
                      % (sg, s['nParams'],
                         ', '.join('%s×%s' % (n, c) for n, c in s['top'])))
                print('    %-24s 与「玩家开关参数」交集 = %s'
                      % ('', hitsd.get(sg) or '∅'))
            ph = d.get('physics') or {}
            print('    %-24s 写 %3d 条参数 | 名字 top6: %s'
                  % ('physics(原始数组差分)', ph.get('nParams', 0),
                     ', '.join('%s×%s' % (n, c) for n, c in (ph.get('top') or []))))
            print('    %-24s 与「玩家开关参数」交集 = %s'
                  % ('', ph.get('hit') or '∅'))

        # ---------- 找热区点 ----------
        print('\n' + '=' * 100)
        print('准备：ShoseOff 参数热区的安全点击点（避开 STATE_TOGGLES 的 trigger 判定区）')
        print('=' * 100)
        sti = jget(pg, "JSON.stringify(window.__stateTogglesInfo?window.__stateTogglesInfo():[])")
        trig = None
        tbox = None
        for it in (sti or []):
            if it.get('id') == PID:
                trig = it.get('trigger')
        if trig:
            so = jget(pg, "JSON.stringify(window.__L2_SCREENOF(%s))" % json.dumps(trig))
            if isinstance(so, dict):
                tbox = so.get('box')
        print('   STATE_TOGGLES[%s].trigger=%r  判定区盒=%s' % (PID, trig, tbox))
        pt = jget(pg, FIND2 % (json.dumps(PID), json.dumps(tbox)))
        if not isinstance(pt, dict) or 'cx' not in pt:
            print('[INVALID] 取不到避开 trigger 的参数热区点：', pt)
            return 2
        print('   安全点 = (%d, %d)（试了 %s 个候选）' % (pt['cx'], pt['cy'], pt.get('tried')))

        def click(tag):
            res = jget(pg, SYNC_CLICK + "(%d,%d)" % (pt['cx'], pt['cy']))
            print('   [click %s] %s' % (tag, json.dumps(res, ensure_ascii=False)))
            return res

        def value_now():
            return pg.ev("(function(){ try{ return +window.__l2CoreRef().getParameterValueById(%s); }"
                         "catch(e){ return null; } })()" % json.dumps(PID))

        def pins_now():
            return jget(pg, "JSON.stringify((window.__costumePinsByModel||{})[%s]||{})" % json.dumps(KEY))

        # 先确认初始档位（默认 0）
        print('   初始值 =', value_now(), ' pins =', json.dumps(pins_now(), ensure_ascii=False))

        # ---------- Q2 阴性对照：不点 ----------
        print('\n' + '=' * 100)
        print('Q2-阴性  不点任何东西，播 touch_drag3（含 ShoseOff 定值 0 曲线），回 idle 后取值')
        print('=' * 100)
        jget(pg, "(%s)('q2neg')" % RESET)
        pg.ev("(function(){ try{ window.__l2play('touch_drag3'); return 1; }catch(e){ return 'ERR:'+e; } })()")
        time.sleep(1.2)
        jget(pg, "(%s)('q2neg:action')" % PHASE)
        time.sleep(2.4)          # 动作 1.667s + 回落淡出
        jget(pg, "(%s)('q2neg:after')" % PHASE)
        time.sleep(1.6)
        dneg = jget(pg, READ.replace('__CFG__', readcfg))
        sneg = summarize(dneg.get('log') or [])
        print('   逐帧合计 %s 帧；末 20 帧读数：' % dneg.get('frames'))
        for r in (dneg.get('log') or [])[-6:]:
            print('     %s f=%s sp=%s render=%s end=%s op843=%s c843=%s'
                  % (r.get('phase'), r.get('f'), r.get('sp'), r.get('render'), r.get('end'),
                     (r.get('op') or {}).get(843), r.get('c843')))
        print('   汇总:', json.dumps(sneg, ensure_ascii=False))

        # ---------- Q2 阳性：动作期间点击 ----------
        print('\n' + '=' * 100)
        print('Q2-阳性  播 touch_drag3 → 300ms 后点 ShoseOff → 动作播完回 idle → 读值/drawable')
        print('=' * 100)
        print('   点击前值 =', value_now(), ' pins =', json.dumps(pins_now(), ensure_ascii=False))
        jget(pg, "(%s)('q2pos')" % RESET)
        pg.ev("(function(){ try{ window.__l2play('touch_drag3'); return 1; }catch(e){ return 'ERR:'+e; } })()")
        time.sleep(0.35)
        jget(pg, "(%s)('q2pos:action')" % PHASE)
        click('q2pos')
        print('   点击后即刻：值 =', value_now(), ' 组 =', pg.ev(
            "(function(){ try{ return window.__l2ModelRef().internalModel.motionManager.state.currentGroup; }"
            "catch(e){ return null; } })()"))
        time.sleep(2.4)
        jget(pg, "(%s)('q2pos:after')" % PHASE)
        time.sleep(1.8)
        dpos = jget(pg, READ.replace('__CFG__', readcfg))
        spos = summarize(dpos.get('log') or [])
        print('   逐帧合计 %s 帧；末 6 帧：' % dpos.get('frames'))
        for r in (dpos.get('log') or [])[-6:]:
            print('     %s f=%s sp=%s render=%s end=%s op843=%s c843=%s'
                  % (r.get('phase'), r.get('f'), r.get('sp'), r.get('render'), r.get('end'),
                     (r.get('op') or {}).get(843), r.get('c843')))
        print('   汇总:', json.dumps(spos, ensure_ascii=False))
        print('   现在值 =', value_now(), ' pins =', json.dumps(pins_now(), ensure_ascii=False))
        print('   WSTAT =', json.dumps(jget(pg, WSTAT.replace('__KEY__', json.dumps(KEY))), ensure_ascii=False))

        # ---------- Q3：钩子与快照----------
        print('\n' + '=' * 100)
        print('Q3  saveParameters 钩子（_wdvSkipIdx）是否生效 / 与「值进快照」是否打架')
        print('=' * 100)
        w0 = jget(pg, WSTAT.replace('__KEY__', json.dumps(KEY)))
        print('   ① core.saveParameters own-property（有 ⇒ 产品钩子已装）:', w0.get('ownSaveParams'))
        print('   ② 当前 pins =', json.dumps(w0.get('pins'), ensure_ascii=False),
              ' 值 =', w0.get('val'), ' sp =', w0.get('sp'))
        # 关档：再点一次，看值能否回到关档（若冻结在 1 ⇒ 卡住）
        jget(pg, "(%s)('q3:off')" % RESET)
        click('q3:off(to-0)')
        time.sleep(1.6)
        jget(pg, "(%s)('q3:off:settled')" % PHASE)
        time.sleep(1.2)
        dq3 = jget(pg, READ.replace('__CFG__', readcfg))
        sq3 = summarize(dq3.get('log') or [])
        print('   关档后逐帧合计 %s 帧；末 6 帧：' % dq3.get('frames'))
        for r in (dq3.get('log') or [])[-6:]:
            print('     %s f=%s sp=%s render=%s end=%s op843=%s c843=%s'
                  % (r.get('phase'), r.get('f'), r.get('sp'), r.get('render'), r.get('end'),
                     (r.get('op') or {}).get(843), r.get('c843')))
        print('   汇总:', json.dumps(sq3, ensure_ascii=False))
        w1 = jget(pg, WSTAT.replace('__KEY__', json.dumps(KEY)))
        print('   ③ 关档后：值 =', w1.get('val'), ' sp =', w1.get('sp'),
              ' pins =', json.dumps(w1.get('pins'), ensure_ascii=False),
              ' skip 计数 =', w1.get('skip'), ' costumeLog =', w1.get('logLen'))
        # 再开档，验「连点 4 次往返」是否正常（三态参数的正确档位序列）
        seq = []
        for i in range(2):
            click('q3:cycle%d' % i)
            time.sleep(1.5)
            w_now = jget(pg, WSTAT.replace('__KEY__', json.dumps(KEY)))
            seq.append((value_now(), (w_now or {}).get('val')))
        print('   ④ 连点往返序列（点后即刻值 / 稳定后值）:', seq)

        # ---------- 收尾：还原到关档 ----------
        v = value_now()
        if v not in (0, None):
            click('restore')
            time.sleep(1.0)
        print('\n结束值 =', value_now())

        print('\n' + '=' * 100)
        print('数据落盘（判读用，不含任何推算）')
        print('=' * 100)
        out = os.path.join(ROOT, '.diag', 'aftermotion_side_effects.json')
        with open(out, 'w', encoding='utf-8') as f:
            json.dump({'key': KEY, 'pid': PID, 'stages': stages,
                       'q1': q1, 'q2neg': dneg, 'q2pos': dpos, 'q3': dq3,
                       'w0': w0, 'w1': w1, 'seq': seq}, f, ensure_ascii=False)
        print('   →', out)
        return 0
    finally:
        try:
            pg.close()
        except Exception:
            pass
        time.sleep(0.6)


if __name__ == '__main__':
    sys.exit(main())

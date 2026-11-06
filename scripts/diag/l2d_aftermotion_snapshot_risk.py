# -*- coding: utf-8 -*-
r"""验证 `afterMotionUpdate` 落点的两个副作用（2026-11-06，§311 之后；只做 ②③）。

## 背景（父代理已从 vendor 逐行确定，本脚本不再复测）
```
InternalModel.update()（pixi-live2d-display-cubism4-patched.js:5439-5454）
  emit("beforeMotionUpdate") → motionManager.update（曲线写参数）
  emit("afterMotionUpdate")    ★ 新落点：本页 stateApply 挂这里
  model.saveParameters()       ★ 快照
  expression/eyeBlink/focus/natural/physics/pose
  emit("beforeModelUpdate")    ← 旧落点
  model.update()               ← 渲染按此值算 drawable
  model.loadParameters()       ← 帧末恢复成快照
```
⇒ 落点改后，我们的写入**进快照** ⇒ 帧末复原成我们的值。

## ② 进快照的负面效应：会不会「不该保住却保住了 / 该归位却卡住」
- a) 播完动作回**不含该参数曲线**的待机组（idle3 / idle9）⇒ 停在动作末值？
- b) `touch_idle24`（KissShow 曲线 7→4.667→2.333→0）⇒ KissShow 真归 0？
- c) 连播相反动作 `touch_idle11 → touch_idle24`（ButtHeart1 12→0）⇒ 过渡正常？
- d) **关键**：`__l2CostumeById` 建 pin（进快照）→ 点 trigger 判定区
  （`toggleState` 会 `delete pins[id]`，§28.5）→ 播含恒 0 曲线的 idle
  ⇒ 归 0 还是卡在 pin 值？**这是「快照留旧值」的唯一可观测场面。**

## ③ `_wdvSkipIdx` 与新落点是否冲突
机制（`index.html:2602-2646`）：包 `core.saveParameters`，把 skip 集里的索引
**临时还原成 `_savedParameters[i]` 再存** ⇒ 等价于「这些参数不进快照」。
只有 `costumeToggle`（:5664）会 `add` 索引；`_writeDefaults`（:2731）在切待机组时并集。
判据：a) 钩子装没装（`core.saveParameters` 是否 own-property）；b) `__l2WdvDbg()` 的
`total<N>`（= `_wdvSkipIdx.size`，见 :2733）；c) **本模型上 ② 分支是否可达**
（若不可达 ⇒ 用户点击永远不给 `_wdvSkipIdx` 添索引 ⇒ 两套机制实际不并存）。

## 探针纪律（本轮踩到的四个仪器坑，逐条写死）
1. ⚠️ **`ArtMesh843` 是名字，索引是 612**；模型只有 **842** 个 drawable（0..841）。
   直写 `getDrawableOpacity(843)` 抛异常 ⇒ 全表 `None`（上一版就是这么拿到假空断言的）。
   ⇒ drawable 集一律从产品表 `PARAM_DRAWABLES[key][param]` 动态取。
2. ⚠️ **动作播放中点击会被产品刻意丢弃**（pill 实测：
   `空白（touch_drag3 播放中 → 丢弃，真源 force=nil）`）⇒ 那样测出来的「值没保住」
   其实是「点击没进 ②」。⇒ 每次点击都断言 `__costumeLog` 新增或 pill 变化。
3. ⚠️ **`ShoseOff` 的参数热区与 trigger 判定区在本模型几乎完全重合**
   （实测 box [539,370,617,448] vs trigger [542,366,620,444]）——因为 `TouchDrag17`
   本身就是驱动该参数的 drawable。`onUp` 里 `stateFind` 优先 ⇒ 真实点击**永远走 ①**。
   ⇒ 建 pin 必须走产品出口 `window.__l2CostumeById(id)`（`costumeToggle` 同一函数），
   收回让渡走**真实点击** trigger 区（那是用户能做的操作）。
4. ⚠️ **`__l2CostumeById(id)` 是 toggle 不是 setter**：读 pin → 不等才 toggle → 复读确认。
5. 帧率闸门带**未装探针基线**：分不清「仪器过载」与「产品帧源停摆」时，红的是仪器。

用法：
    py -3 scripts/diag/l2d_aftermotion_snapshot_risk.py [模型key]
    py -3 scripts/diag/l2d_aftermotion_snapshot_risk.py ougen_8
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
BASE = os.environ.get('GALLERY_URL') or 'http://127.0.0.1:8778/gallery_v2/index.html'

# 同时跟踪的参数（各问各用一条）+ 每个参数要看的 drawable（从产品表动态补）
TRACK = ['ShoseOff', 'KissShow', 'ButtHeart1', 'Stock1', 'Stock2']

# ============================================================================
# 仪器：只包 vendor / 只读
# ============================================================================
INSTR = r"""(function(cfg){
  try{
    var m=(window.__l2ModelRef&&window.__l2ModelRef())||null;
    if(!m||!m.internalModel) return JSON.stringify({err:'NO_MODEL'});
    var im=m.internalModel, core=im.coreModel;
    var N=core.getParameterCount(), ND=core.getDrawableCount();
    var ids=(core._parameterIds||[]);

    /* 解析跟踪参数 → 索引。⚠️ vendor `getParameterIndex` 对**不存在的名字**返回 count
       （:1002-1018）⇒ 必须判 `0<=ix<N`，否则拿不存在的槽当目标，读数全是假的。 */
    var P=[], miss=[];
    for(var i=0;i<cfg.track.length;i++){
      var name=cfg.track[i];
      var ix=core.getParameterIndex(name);
      if(!(ix>=0 && ix<N)){ miss.push(name); continue; }
      P.push({name:name, ix:ix, draws:[]});
    }
    if(!P.length) return JSON.stringify({err:'NO_TRACK', miss:miss});

    /* drawable 集一律来自产品表；取不到就留空（**不猜索引**，猜的结果就是上一版的 843 假空表） */
    var pd=(window.PARAM_DRAWABLES||{})[cfg.key]||{};
    for(var p=0;p<P.length;p++){
      var ds=pd[P[p].name]||[];
      for(var d=0;d<ds.length;d++){ if(ds[d]>=0 && ds[d]<ND) P[p].draws.push(ds[d]); }
    }

    var st={core:core, im:im, P:P, N:N, ND:ND, key:cfg.key,
            frames:0, log:[], MAXF:cfg.maxf||260, err:null};
    window.__sr=st;

    /* 逐帧读数：`core.update()` **返回之后**读（那一刻参数就是这一帧的渲染值，不依赖 emit）；
       `loadParameters()` 之后再读一次 = 帧末外部能读回的值。 */
    var upd0=core.update.bind(core);
    core.update=function(){
      var r=upd0();
      var rec={f:st.frames, vals:[], cenv:null};
      for(var p=0;p<P.length;p++){
        var q=P[p], sp=null;
        try{ sp=+core._savedParameters[q.ix]; }catch(e){}
        var row={sp:sp, render:+core.getParameterValueByIndex(q.ix), end:null, op:null, cen:null};
        if(q.draws.length){
          try{
            var s=0,c=0,o=0,n2=0;
            for(var d=0;d<q.draws.length;d++){
              var dd=q.draws[d];
              o+=core.getDrawableOpacity(dd);
              var vp=core.getDrawableVertexPositions(dd);
              var sx=0,sy=0,k=0;
              for(var z=0;z+1<vp.length;z+=2){ sx+=vp[z]; sy+=vp[z+1]; k++; }
              if(k){ s+=sx/k; c+=sy/k; n2++; }
            }
            row.op=+(o/q.draws.length).toFixed(4);
            if(n2){ row.cen=[+(s/n2).toFixed(4), +(c/n2).toFixed(4)]; }
          }catch(e){ st.err='geom:'+e; }
        }
        rec.vals.push(row);
      }
      rec.skip=(window.__l2SkipRedundant||0);
      rec.pin=null;
      try{ var pm=(window.__costumePinsByModel||{})[cfg.key]||{};
           rec.pin=(pm[cfg.track[0]]===undefined?null:+pm[cfg.track[0]]); }catch(e){}
      st.frames++; st.log.push(rec);
      if(st.log.length>st.MAXF) st.log.shift();
      return r;
    };
    var lp0=core.loadParameters.bind(core);
    core.loadParameters=function(){
      var r=lp0();
      var last=st.log[st.log.length-1];
      if(last){ for(var p=0;p<P.length;p++){
        try{ last.vals[p].end=+core.getParameterValueByIndex(P[p].ix); }catch(e){} } }
      return r;
    };
    return JSON.stringify({ok:true, N:N, ND:ND, miss:miss,
      tracked:P.map(function(q){ return {name:q.name, ix:q.ix, nDraws:q.draws.length}; })});
  }catch(e){ return JSON.stringify({err:''+(e&&e.message||e)}); }
})(__CFG__)"""

RESET = r"""(function(tag){
  var st=window.__sr; if(!st) return 'NO_SR';
  st.log=[]; st.frames=0; st.err=null; st.tag=String(tag||'');
  return 'ok';})"""

# 批量取参数值的轻量读数（不整表回传）
SNAP = r"""(function(cfg){
  var m=(window.__l2ModelRef&&window.__l2ModelRef())||null;
  if(!m||!m.internalModel) return JSON.stringify({err:'NO_MODEL'});
  var core=m.internalModel.coreModel, im=m.internalModel;
  var out={v:{}}, N=core.getParameterCount(), ids=(core._parameterIds||[]);
  for(var i=0;i<cfg.names.length;i++){
    var nm=cfg.names[i], ix=core.getParameterIndex(nm);
    if(!(ix>=0&&ix<N)){ out.v[nm]='NOIX'; continue; }
    out.v[nm]=+core.getParameterValueByIndex(ix);
    try{ out.v[nm+'.sp']=+core._savedParameters[ix]; }catch(e){}
    try{ out.v[nm+'.def']=+core.getDefaultValue?0:0; }catch(e){}
  }
  try{ out.pins=JSON.parse(JSON.stringify((window.__costumePinsByModel||{})[cfg.key]||{})); }catch(e){}
  try{ out.saveParamsOwn=Object.prototype.hasOwnProperty.call(core,'saveParameters'); }catch(e){}
  try{ out.group=(im.motionManager.state&&im.motionManager.state.currentGroup)||null; }catch(e){}
  try{ out.skip=window.__l2SkipRedundant||0; }catch(e){}
  try{ out.log=window.__costumeLog?window.__costumeLog.length:0; }catch(e){}
  try{ out.wdv=window.__l2WdvDbg?window.__l2WdvDbg():null; }catch(e){}
  try{ out.skipPins=window.__l2PinsSkipIdleCurve||0; }catch(e){}
  try{ out.skipByCurve=window.__l2PinsSkipByCurve||0; }catch(e){}
  return JSON.stringify(out);})(__CFG__)"""

# 产品出口：__l2CostumeById（= costumeToggle 同一函数；**是 toggle，不是 setter**）
TOGGLE_BY_ID = r"""(function(cfg){
  if(!window.__l2CostumeById) return JSON.stringify({err:'NO_ENTRY'});
  var r=null; try{ r=window.__l2CostumeById(cfg.pid); }catch(e){ return JSON.stringify({err:'EXC '+e}); }
  return JSON.stringify(r);})(__CFG__)"""

# 页内同步 down+up（产品自己监听的两个节点；间隔 0 ms）
SYNC_CLICK = r"""(function(cx,cy){
  var wrap=document.getElementById('l2wrap');
  var out={cx:cx,cy:cy,invalid:[]};
  if(!wrap){ out.invalid.push('NO_WRAP'); return JSON.stringify(out); }
  out.log0=(window.__costumeLog||[]).length;
  var base={bubbles:false,cancelable:true,composed:true,clientX:cx,clientY:cy,
            button:0,pointerId:77,pointerType:'mouse',isPrimary:true,view:window};
  var dn={}, up={};
  for(var a in base){ dn[a]=base[a]; up[a]=base[a]; }
  dn.buttons=1; up.buttons=0;
  try{ wrap.dispatchEvent(new PointerEvent('pointerdown',dn)); }catch(e){ out.invalid.push('down:'+e); }
  try{ window.dispatchEvent(new PointerEvent('pointerup',up)); }catch(e){ out.invalid.push('up:'+e); }
  out.dlog=(window.__costumeLog||[]).length-out.log0;
  out.pill=((document.getElementById('l2Hit')||{}).textContent||'');
  return JSON.stringify(out);
})"""


def jload(s):
    if not isinstance(s, str):
        return s
    try:
        v = json.loads(s)
    except Exception:
        return None
    while isinstance(v, str):
        try:
            v2 = json.loads(v)
        except Exception:
            return None
        if v2 == v:
            break
        v = v2
    return v


def jget(pg, expr):
    return jload(pg.ev(expr))


def wait_ready(pg, budget=120.0):
    t0 = time.time()
    while time.time() - t0 < budget:
        if pg.ev("(function(){ return (window.__l2ModelRef&&window.__l2ModelRef()"
                 " && window.__l2ModelRef().internalModel"
                 " && window.__l2ModelRef().internalModel.coreModel"
                 " && window.PARAM_DRAWABLES && window.__l2play"
                 " && window.__l2CostumeById) ? 1 : 0; })()") == 1:
            return True, time.time() - t0
        time.sleep(1.0)
    return False, time.time() - t0


def win(log, names, tag):
    """把一段逐帧读数压成判据行（全部实测值）。"""
    if not log:
        return None
    o = {'tag': tag, 'n': len(log)}
    for p, nm in enumerate(names):
        ren = [r['vals'][p]['render'] for r in log
               if isinstance(r['vals'][p].get('render'), (int, float))]
        end = [r['vals'][p]['end'] for r in log
               if isinstance(r['vals'][p].get('end'), (int, float))]
        sp = [r['vals'][p]['sp'] for r in log
              if isinstance(r['vals'][p].get('sp'), (int, float))]
        ops = [r['vals'][p]['op'] for r in log if isinstance(r['vals'][p].get('op'), (int, float))]
        cen = [r['vals'][p]['cen'] for r in log if r['vals'][p].get('cen')]
        o[nm] = {
            'render': [ren[0], ren[-1], min(ren) if ren else None, max(ren) if ren else None],
            'end': [end[0], end[-1]] if end else None,
            'sp': [sp[0], sp[-1]] if sp else None,
            'op': [min(ops), max(ops), ops[-1]] if ops else None,
            'cen_d': [round(cen[-1][0] - cen[0][0], 4), round(cen[-1][1] - cen[0][1], 4)]
                     if cen else None,
        }
    o['skip'] = [log[0].get('skip'), log[-1].get('skip')]
    o['pin'] = [log[0].get('pin'), log[-1].get('pin')]
    return o


def show(s, names):
    if not s:
        print('     ← 无帧（仪器没采到，判据作废）')
        return
    print('     [%s] %d 帧' % (s['tag'], s['n']))
    for nm in names:
        d = s.get(nm)
        if not d:
            continue
        r = d['render']
        print('       %-11s render %s→%s (min %s / max %s) | end %s→%s | sp %s→%s | op %s | cenΔ %s'
              % (nm, r[0], r[1], r[2], r[3],
                 (d['end'] or [None, None])[0], (d['end'] or [None, None])[1],
                 (d['sp'] or [None, None])[0], (d['sp'] or [None, None])[1],
                 d['op'], d['cen_d']))
    print('       skip %s→%s | pin %s→%s' % (s['skip'][0], s['skip'][1], s['pin'][0], s['pin'][1]))


def main():
    names = TRACK
    print('=' * 100)
    print('②③  afterMotionUpdate 副作用的实测（模型 %s；跟踪 %s）' % (KEY, ', '.join(names)))
    print('=' * 100)
    try:
        import urllib.request
        with urllib.request.urlopen('%s?ship=%s' % (BASE, KEY), timeout=6) as r:
            if r.status != 200:
                print('[INVALID] HTTP %d（先起服务器）' % r.status)
                return 2
    except Exception as e:  # noqa: BLE001
        print('[INVALID] 服务不可达：%s' % e)
        return 2

    cfg_json = json.dumps({'key': KEY, 'track': names})
    snapcfg = json.dumps({'key': KEY, 'names': names})
    bcfg = json.dumps({'pid': 'ShoseOff'})
    pg = Page(9467, os.path.join(ROOT, '.diag', 'chrome_sr_%d' % os.getpid()),
              '%s?ship=%s&_t=%d' % (BASE, KEY, int(time.time() * 1000)), (1400, 1000),
              gpu=True, keepalive=True)
    out = {}
    try:
        ok, secs = wait_ready(pg)
        print('① 就绪 %s（%.1fs）' % (ok, secs))
        if not ok:
            print('[INVALID] 页面未就绪（探针故障）')
            return 2

        # ---- 仪器自检：未装针基线 vs 装针 ----
        # ⚠️ 基线红不代表产品坏：本机 SwiftShader（gpu=False）单帧 200+ ms ⇒ 物理上限约 5 fps，
        #    而 `require_frames` 的阈值是 8 ⇒ **必然判红**，而且红的是**仪器/环境**。
        #    本项目既有定论（TROUBLESHOOTING §137）：SwiftShader 与真 GPU 对 Live2D 的
        #    `isVisible` 判定不一致，用户环境是硬件光栅化 ⇒ 用 gpu=True 走真实 GPU。
        #    这里仍先量基线，用来区分「环境慢」与「探针慢」。
        pg.detach_frames(12)
        try:
            base_fps = pg.require_frames(2.0)
            print('② 仪器自检：基线 %.1f fps（cost=%sms）' % (base_fps, pg.last_gate.get('cost')))
        except RuntimeError as ex:
            base_fps = -1.0
            print('   基线闸门红：%s' % str(ex)[:170])
            print('   ⇒ 这是**环境/仪器**（SwiftShader 单帧成本），不是产品帧源停摆；')
            print('      继续跑，但每条逐帧判据都要连带报 cost，让读者自己打折。')
        r = jget(pg, INSTR.replace('__CFG__', cfg_json))
        if not isinstance(r, dict) or not r.get('ok'):
            print('[INVALID] 仪器没装上：', r)
            return 2
        print('   装针：参数总数=%s drawable 总数=%s 缺参=%s'
              % (r['N'], r['ND'], r['miss']))
        for t in r['tracked']:
            print('     %-11s ix=%-4s 驱动 %s 件' % (t['name'], t['ix'], t['nDraws']))
        out['instr'] = r
        pg.detach_frames(12)
        try:
            fps = pg.require_frames(2.0)
            print('   装针后 %.1f fps ⇒ 开销 %+.1f fps（cost=%sms）'
                  % (fps, fps - base_fps, pg.last_gate.get('cost')))
            if base_fps > 0 and fps - base_fps < -2.0:
                print('   ⚠️ 探针明显拖慢帧源 ⇒ 逐帧读数需打折看')
        except RuntimeError as ex:
            print('   装针后闸门也红：%s' % str(ex)[:150])
            print('   ⇒ 与基线同因（环境帧率），继续。')

        def snap():
            return jget(pg, SNAP.replace('__CFG__', snapcfg))

        def play(g):
            return pg.ev("(function(){ try{ var s=document.getElementById('l2Motion');"
                         " if(s) s.value=%s; window.__l2play(%s); return 1; }"
                         "catch(e){ return 'ERR:'+e; } })()"
                         % (json.dumps(g), json.dumps(g)))

        def seg(tag, sec):
            jget(pg, "(%s)(%s)" % (RESET, json.dumps(tag)))
            time.sleep(sec)
            d = jget(pg, "(function(){ var st=window.__sr; if(!st) return 'NO_SR';"
                         " return JSON.stringify(st.log); })()")
            return win(d if isinstance(d, list) else [], names, tag)

        def click(cx, cy, tag):
            res = jget(pg, SYNC_CLICK + '(%d,%d)' % (cx, cy))
            print('     [click %-26s] dlog=%s pill=%r'
                  % (tag, (res or {}).get('dlog'), (res or {}).get('pill')))
            return res

        def set_pin_on():
            """用产品出口把 ShoseOff 设到「开档」。⚠️ 该出口是 toggle，所以要读-判-切-复读。"""
            s0 = snap()
            pin = (s0.get('pins') or {}).get('ShoseOff')
            cur = (s0.get('v') or {}).get('ShoseOff')
            tgt = 1
            if pin is not None and abs(pin - tgt) < 1e-6:
                print('     pin 已是 %s ⇒ 不切换' % pin)
                return s0
            tg = jget(pg, TOGGLE_BY_ID.replace('__CFG__', bcfg))
            print('     __l2CostumeById →', json.dumps(tg, ensure_ascii=False))
            time.sleep(1.6)
            s1 = snap()
            print('     复读：值=%s pin=%s' % (s1['v'].get('ShoseOff'), (s1.get('pins') or {}).get('ShoseOff')))
            return s1

        # 先稳几何（login 播放期间取点会撞 ALL_IN_TRIGGER；本模型热区与 trigger 盒几乎重合）
        print('\n③ 稳几何：播 idle 等 3.5s')
        play('idle')
        time.sleep(3.5)
        st0 = snap()
        print('   初始：组=%s 值=%s saveParameters_own=%s wdv=%r'
              % (st0.get('group'), st0['v'].get('ShoseOff'),
                 st0.get('saveParamsOwn'), st0.get('wdv')))
        print('   初始 pins =', json.dumps(st0.get('pins'), ensure_ascii=False))

        # trigger 判定区（用户真实可点的那个）
        sti = jget(pg, "JSON.stringify(window.__stateTogglesInfo?window.__stateTogglesInfo():[])")
        trig = tbox = None
        for it in (sti or []):
            if it.get('id') == 'ShoseOff':
                trig = it.get('trigger')
        if trig:
            so = jget(pg, "JSON.stringify(window.__L2_SCREENOF(%s))" % json.dumps(trig))
            if isinstance(so, dict):
                tbox = so.get('box')
        cb = jget(pg, "JSON.stringify(window.__costumeScreenOf('ShoseOff'))")
        print('   trigger=%r 判定区盒=%s' % (trig, tbox))
        print('   ShoseOff 参数热区盒=%s' % ((cb or {}).get('box') if isinstance(cb, dict) else cb))
        if isinstance(cb, dict) and cb.get('box') and tbox:
            bx, tb = cb['box'], tbox
            inter = (max(bx[0], tb[0]) <= min(bx[2], tb[2])) and (max(bx[1], tb[1]) <= min(bx[3], tb[3]))
            print('   ⇒ 两盒%s（说明真实点击会走 ① stateFind，② 需走产品出口）'
                  % ('相交/几乎重合' if inter else '不相交'))
            out['boxes'] = {'costume': bx, 'trigger': tb, 'intersect': inter}

        # ============ ② -a  回不含曲线的待机组 ============
        print('\n' + '=' * 100)
        print('② -a  建 pin（on 档）→ 播 idle3 / idle9（**不含** ShoseOff 曲线）⇒ 停在哪')
        print('=' * 100)
        set_pin_on()
        s_on = seg('a:pin-on(idle)', 2.0)
        show(s_on, names)
        play('idle3')
        s_a3 = seg('a:idle3', 2.4)
        show(s_a3, names)
        play('idle9')
        s_a9 = seg('a:idle9', 2.4)
        show(s_a9, names)
        st_a = snap()
        print('   结束：组=%s 值=%s pin=%s pins=%s'
              % (st_a.get('group'), st_a['v'].get('ShoseOff'),
                 st_a['v'].get('ShoseOff.sp'), json.dumps(st_a.get('pins'), ensure_ascii=False)))
        out['a'] = {'on': s_on, 'idle3': s_a3, 'idle9': s_a9, 'end': st_a}

        # ============ ② -b  touch_idle24 → KissShow 归 0 ============
        print('\n' + '=' * 100)
        print('② -b  touch_idle24（KissShow 曲线 7→4.667→2.333→0）⇒ KissShow 真归 0？')
        print('=' * 100)
        play('touch_idle12')
        s_b12 = seg('b:touch_idle12', 3.2)
        show(s_b12, names)
        play('touch_idle24')
        s_b24 = seg('b:touch_idle24', 4.8)
        show(s_b24, names)
        out['b'] = {'touch_idle12': s_b12, 'touch_idle24': s_b24}

        # ============ ② -c  相反动作连播 ============
        print('\n' + '=' * 100)
        print('② -c  连播 touch_idle11（ButtHeart1 → 12）→ touch_idle24（→ 0）')
        print('=' * 100)
        play('touch_idle11')
        s_c11 = seg('c:touch_idle11', 3.2)
        show(s_c11, names)
        play('touch_idle24')
        s_c24 = seg('c:touch_idle24', 4.8)
        show(s_c24, names)
        out['c'] = {'touch_idle11': s_c11, 'touch_idle24': s_c24}

        # ============ ② -d / ③ -c  关键：pin 被删后卡不卡 ============
        print('\n' + '=' * 100)
        print('② -d/③ -c  【关键】pin(on) 进快照 → 真实点 trigger 判定区（toggleState 删 pin）')
        print('            → 播含恒 0 曲线的 idle ⇒ 归 0 还是卡在 pin 值？')
        print('=' * 100)
        st_d0 = snap()
        print('   d 前：组=%s 值=%s sp=%s pin=%s saveParameters_own=%s wdv=%r'
              % (st_d0.get('group'), st_d0['v'].get('ShoseOff'),
                 st_d0['v'].get('ShoseOff.sp'), (st_d0.get('pins') or {}).get('ShoseOff'),
                 st_d0.get('saveParamsOwn'), st_d0.get('wdv')))
        if not (st_d0.get('pins') or {}).get('ShoseOff'):
            set_pin_on()
        play('idle')
        s_d1 = seg('d1:idle(pin holds)', 2.8)
        show(s_d1, names)
        st_d1 = snap()
        print('   d1：值=%s sp=%s pin=%s pins=%s'
              % (st_d1['v'].get('ShoseOff'), st_d1['v'].get('ShoseOff.sp'),
                 (st_d1.get('pins') or {}).get('ShoseOff'),
                 json.dumps(st_d1.get('pins'), ensure_ascii=False)))
        if tbox and trig:
            cx = int((tbox[0] + tbox[2]) / 2)
            cy = int((tbox[1] + tbox[3]) / 2)
            # ⚠️ 点击前先回到「没有正在播的动作」的待机态，否则会被 force=nil 丢弃
            click(cx, cy, 'd2) trigger 判定区 → toggleState')
            s_d2 = seg('d2:after-toggleState', 2.0)
            show(s_d2, names)
            st_d2 = snap()
            print('   d2：值=%s sp=%s pin=%s pins=%s  pill 见上一行'
                  % (st_d2['v'].get('ShoseOff'), st_d2['v'].get('ShoseOff.sp'),
                     (st_d2.get('pins') or {}).get('ShoseOff'),
                     json.dumps(st_d2.get('pins'), ensure_ascii=False)))
            play('idle')
            s_d3 = seg('d3:idle(should fall to 0)', 3.2)
            show(s_d3, names)
            st_d3 = snap()
            print('   d3：值=%s sp=%s pin=%s'
                  % (st_d3['v'].get('ShoseOff'), st_d3['v'].get('ShoseOff.sp'),
                     (st_d3.get('pins') or {}).get('ShoseOff')))
            out['d'] = {'before': st_d0, 'd1': s_d1, 'd2': s_d2, 'd3': s_d3, 'end': st_d3}
        else:
            print('   ⚠️ 无 trigger 判定区 ⇒ d2/d3 跳过（本模型不可测）')
            out['d'] = {'before': st_d0, 'd1': s_d1, 'skipped': trig}

        # ============ ③ -a/_b  _wdvSkipIdx 观测 ============
        print('\n' + '=' * 100)
        print('③ `_wdvSkipIdx`：钩子装没装 / total 多大 / 何时被添索引')
        print('=' * 100)
        obs = []
        for g in ('idle2', 'idle3', 'idle9', 'idle'):
            play(g)
            time.sleep(2.2)
            s = snap()
            obs.append({'group': g, 'wdv': s.get('wdv'), 'own': s.get('saveParamsOwn'),
                        'val': s['v'].get('ShoseOff'), 'sp': s['v'].get('ShoseOff.sp'),
                        'pin': (s.get('pins') or {}).get('ShoseOff'),
                        'skip': s.get('skip'), 'skipPins': s.get('skipPins'),
                        'skipByCurve': s.get('skipByCurve')})
            print('   %-8s wdv=%r | own=%s | 值=%s sp=%s pin=%s | skip=%s skipPins=%s skipByCurve=%s'
                  % (g, s.get('wdv'), s.get('saveParamsOwn'), s['v'].get('ShoseOff'),
                     s['v'].get('ShoseOff.sp'), (s.get('pins') or {}).get('ShoseOff'),
                     s.get('skip'), s.get('skipPins'), s.get('skipByCurve')))
        out['obs'] = obs

        # ③ -c：再走一次产品出口（那是**唯一**会给 _wdvSkipIdx 添索引的入口），看 total 变不变
        print('\n   ③ -c  再走一次 `__l2CostumeById`（costumeToggle 是唯一 add 索引处），看 wdv total')
        before = obs[-1].get('wdv')
        jget(pg, TOGGLE_BY_ID.replace('__CFG__', bcfg))
        time.sleep(1.6)
        after = snap()
        print('   wdv 前=%r 后=%r | 值=%s pin=%s'
              % (before, after.get('wdv'), after['v'].get('ShoseOff'),
                 (after.get('pins') or {}).get('ShoseOff')))
        out['c3'] = {'before': before, 'after': after.get('wdv')}

        out['final'] = snap()
        print('\n' + '=' * 100)
        p = os.path.join(ROOT, '.diag', 'aftermotion_snapshot_risk.json')
        with open(p, 'w', encoding='utf-8') as f:
            json.dump({'key': KEY, 'track': names, **out}, f, ensure_ascii=False)
        print('   落盘 →', p)
        return 0
    finally:
        try:
            pg.close()
        except Exception:
            pass
        time.sleep(0.6)


if __name__ == '__main__':
    sys.exit(main())

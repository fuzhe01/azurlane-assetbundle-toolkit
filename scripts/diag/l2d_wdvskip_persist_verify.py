# -*- coding: utf-8 -*-
r"""② `_wdvSkipIdx` 现在还剩什么用：它是否造成**同型于 §320 的「永久挡住」**。

## 机制（`index.html:2644-2688` 包 `core.saveParameters`，`index.html:2773` 喂索引）
```
对 skip 集里每个 i：
    cur = getParameterValueByIndex(i)
    setParameterValueByIndex(i, _savedParameters[i])   ← 把当前值临时还原成**旧快照**
orig()                                                 ← 于是存回去的仍是旧快照
finally: setParameterValueByIndex(i, cur)              ← 复原当前值
⇒ 对 skip 集里的索引：**当前值永远进不了快照**（快照被冻在最后一次外部写入）
```
索引来源：`_writeDefaults(targetGroup)` 里「上一待机组有曲线 + 当前值≠默认」的那些索引，
每行是 `_wdvSkipIdx.add(i)`。全代码**只有 add，没有 delete / clear**（§320 删掉的是
`costumeToggle` 那处 add，不是这个 delete 缺失）。
`_writeDefaults` 由 `play()`（:3959）在切到待机组时调用 ⇒ **每次切待机组都可能 net +N**。

## 三个问题（a/b/c）
- **a** 某参数在 idle 曲线里（`ShoseOff`）⇒ 切到不含它的 `idle3` ⇒ 被加进 skip ⇒ 快照不跟随？
- **b** 再切回 `idle`（有曲线）/ 再切 `idle3` ⇒ 是否被**移出** skip？（若不移出 ⇒ 永久挡住）
- **c** Proxy 拦 `_savedParameters` 写 + 包 `saveParameters`，看快照到底有没有跟随当前值

## 判据与对照（缺任一条都无区分力）
1. **S0 冷启动阳性对照**：未建 pin、未切待机组时，`写0.7 → saveParameters()` 必须**进快照**。
   若这条不成立 ⇒ 实验方法无效，后面所有「被挡住」作废。
2. **S2 期望挡住的阳性**：建 pin（值=1）→ 切 `idle3` → 同一测试若**不进快照** ⇒ skip 确实生效
   （这条同时证明仪器有区分力：同一个测试在同一次会话里，先 PASS 后 BLOCK）。
3. **S3/S4 持久性**：收回 pin（真实点 trigger → `toggleState`）后再测、再切一次待机组后再测
   —— 若**仍 BLOCK** ⇒ 永久挡住（§320 同型缺陷）。
4. **c 段**：逐帧 `saveParameters` 前后读 `sp[ix]` —— 若 skip 生效，快照恒为冻结值、
   与当帧渲染值不同（这就是"永久挡住"在数据层的形态）。

⚠️ 三态参数 `ShoseOff` 值域 `-1/0/1`；写 `0.7` 在值域内，但**必须在一次页内同步调用里**
完成「写值 → saveParameters → 读快照」，中间不能插帧（否则曲线/paramExec 先改掉当前值）。

用法：
```
py -3 scripts/diag/l2d_wdvskip_persist_verify.py ougen_8 ShoseOff
```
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

POS = [a for a in sys.argv[1:] if not a.startswith('--')]
KEY = POS[0] if POS else 'ougen_8'
PID = POS[1] if len(POS) > 1 else 'ShoseOff'
BASE = os.environ.get('GALLERY_URL') or 'http://127.0.0.1:8778/gallery_v2/index.html'

# ① 装针：包 saveParameters（**先于产品钩子**，这样看到的是产品钩子处理后的真实存档动作）
#    包 core.update：逐帧 sp@entry / render
#    Proxy 拦 _savedParameters 的写（只统计目标索引，O(1)）
INSTR = r"""(function(cfg){
  try{
    var m=(window.__l2ModelRef&&window.__l2ModelRef())||null;
    if(!m||!m.internalModel) return JSON.stringify({err:'NO_MODEL'});
    var im=m.internalModel, core=im.coreModel;
    var N=core.getParameterCount();
    var IX=core.getParameterIndex(cfg.pid);
    if(!(IX>=0 && IX<N)) return JSON.stringify({err:'NO_IX', IX:IX, N:N});
    var st={core:core, im:im, IX:IX, N:N, log:[], saves:[], frames:0, spW:[], MAXF:4000};
    window.__sk=st;

    /* --- Proxy：只看目标索引的写入 --- */
    var raw=core._savedParameters;
    if(raw && !raw.__skProxied){
      var px=new Proxy(raw,{set:function(t,k,v){
        if(typeof k==='string' && +k===IX) st.spW.push(v);
        t[k]=v; return true; }});
      try{ Object.defineProperty(px,'__skProxied',{value:1,enumerable:false}); }catch(e){}
      core._savedParameters=px;
      st.proxy=true;
    }

    /* --- saveParameters：记录前后 sp[IX] --- */
    var sp0=core.saveParameters.bind(core);
    var saveWrapped=false;
    core.saveParameters=function(){
      saveWrapped=true;
      var b=null,a=null;
      try{ b=+core._savedParameters[IX]; }catch(e){}
      var r=sp0();
      try{ a=+core._savedParameters[IX]; }catch(e){}
      st.saves.push({f:st.frames, b:b, a:a, ch:(b!==a)});
      if(st.saves.length>st.MAXF) st.saves.shift();
      return r;
    };

    /* --- 逐帧 --- */
    var upd0=core.update.bind(core);
    core.update=function(){
      var spE=null; try{ spE=+core._savedParameters[IX]; }catch(e){}
      var cg=null;
      try{ cg=(im.motionManager&&im.motionManager.state)?im.motionManager.state.currentGroup:null; }catch(e){}
      var cd=null;
      try{ var cs=window.__l2CurveSetOf?window.__l2CurveSetOf(String(cg||'')):null;
           cd=(cs&&cs.has)? cs.has(String(cfg.pid)) : null; }catch(e){}
      var r=upd0();
      var rn=+core.getParameterValueByIndex(IX);
      st.log.push({f:st.frames, spE:spE, render:rn, cg:cg, curve:cd});
      if(st.log.length>st.MAXF) st.log.shift();
      st.frames++;
      return r;
    };
    st.saveWrapped=function(){ return saveWrapped; };
    return JSON.stringify({ok:true, IX:IX, N:N, proxy:!!st.proxy,
      def:+core.getParameterDefaultValue(IX),
      lo:+core.getParameterMinimumValue(IX), hi:+core.getParameterMaximumValue(IX)});
  }catch(e){ return JSON.stringify({err:''+(e&&e.message||e)}); }
})(__CFG__)"""

# 同步 A/B：写 0.7 → saveParameters() → 读快照（中间不许有帧）
AB = r"""(function(IX,CTRL){
  try{
    var st=window.__sk; if(!st) return JSON.stringify({err:'NO_SK'});
    var core=st.core;
    /* A 组：对照索引（0 号参数，几乎不可能被 skip） */
    var cOld=+core._savedParameters[CTRL];
    core.setParameterValueByIndex(CTRL,0.7);
    core.saveParameters();
    var cNew=+core._savedParameters[CTRL];
    core.setParameterValueByIndex(CTRL,cOld);
    /* B 组：目标索引 */
    var bOld=+core._savedParameters[IX];
    var bCur=+core.getParameterValueByIndex(IX);
    core.setParameterValueByIndex(IX,0.7);
    core.saveParameters();
    var bNew=+core._savedParameters[IX];
    /* ★ 复原（上一版没复原 ⇒ 0.7 留在存档里 ⇒ 后面 pin 建不到 1，判据全被污染） */
    try{ core._savedParameters[IX]=bOld; core.setParameterValueByIndex(IX,bCur); }catch(e){}
    try{ core._savedParameters[CTRL]=cOld; }catch(e){}
    return JSON.stringify({
      hookOwn:Object.prototype.hasOwnProperty.call(core,'saveParameters'),
      probeWrapped:(st.saveWrapped?st.saveWrapped():false),
      A:{before:cOld, after:cNew, pass:Math.abs(cNew-0.7)<1e-6},
      B:{before:bOld, after:bNew, blocked:Math.abs(bNew-0.7)>=1e-6},
      curAfter:+core.getParameterValueByIndex(IX)});
  }catch(e){ return JSON.stringify({err:''+(e&&e.message||e)}); }
})(__IX__,__CTRL__)"""

RESET = r"""(function(){ var st=window.__sk; if(!st) return 'NO_SK';
  st.log=[]; st.saves=[]; st.frames=0; st.spW=[]; return 'ok';})"""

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
  out.pin=(function(){ var pm=(window.__costumePinsByModel||{})[__KEY__]||{};
             return (pm[__PID__]===undefined?null:pm[__PID__]); })();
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


def jget(pg, e):
    return jload(pg.ev(e))


def main():
    print('=' * 96)
    print('② `_wdvSkipIdx` 是否还造成永久挡住 —— %s / %s' % (KEY, PID))
    print('=' * 96)
    try:
        import urllib.request
        with urllib.request.urlopen('%s?ship=%s' % (BASE, KEY), timeout=6) as r:
            if r.status != 200:
                print('[INVALID] HTTP %d' % r.status)
                return 2
    except Exception as e:  # noqa: BLE001
        print('[INVALID] 服务不可达：%s' % e)
        return 2

    cfgj = json.dumps({'pid': PID, 'key': KEY})
    pg = Page(9473, os.path.join(ROOT, '.diag', 'chrome_wdv_%d' % os.getpid()),
              '%s?ship=%s&_t=%d' % (BASE, KEY, int(time.time() * 1000)), (1400, 1000),
              gpu=True, keepalive=True)
    out = {}
    try:
        ok = 0
        for _ in range(90):
            ok = pg.ev("(function(){ return (window.__l2ModelRef&&window.__l2ModelRef()"
                       " && window.__l2play && typeof window.__stateTogglesInfo==='function') ? 1 : 0; })()")
            if ok == 1:
                break
            time.sleep(1.0)
        if ok != 1:
            print('[INVALID] 模型未就绪')
            return 2
        pg.detach_frames(12)
        try:
            print('帧率 %.1f fps（cost=%sms）' % (pg.require_frames(2.0), pg.last_gate.get('cost')))
        except RuntimeError as ex:
            print('帧率闸门红（环境，继续）：%s' % str(ex)[:110])

        r = jget(pg, INSTR.replace('__CFG__', cfgj))
        print('① 装针:', json.dumps(r, ensure_ascii=False))
        if not isinstance(r, dict) or not r.get('ok'):
            return 2
        IX = r['IX']
        out['instr'] = r

        def play(g):
            return pg.ev("(function(){ try{ var s=document.getElementById('l2Motion');"
                         " if(s) s.value=%s; window.__l2play(%s); return 1; }"
                         "catch(e){ return 'ERR:'+e; } })()"
                         % (json.dumps(g), json.dumps(g)))

        def ab():
            return jget(pg, (AB.replace('__IX__', str(IX)).replace('__CTRL__', '0')))

        def seg(sec=1.6):
            # ⚠️ 必须**调用** RESET（上一版把函数表达式当语句发过去 ⇒ 从不执行 ⇒ 窗口跨段累积）
            jget(pg, RESET + '()')
            time.sleep(sec)
            d = jget(pg, "(function(){ var st=window.__sk; if(!st) return 'NO_SK';"
                         " return JSON.stringify({log:st.log, saves:st.saves.slice(-12),"
                         "  spW:st.spW.slice(-12), spWn:st.spW.length,"
                         "  wdv:(window.__l2WdvDbg?window.__l2WdvDbg():null),"
                         "  pin:(function(){ var pm=(window.__costumePinsByModel||{})[__KEY__]||{};"
                         "    return (pm[__PID__]===undefined?null:+pm[__PID__]); })()}); })()"
                         .replace('__KEY__', json.dumps(KEY)).replace('__PID__', json.dumps(PID)))
            return d if isinstance(d, dict) else {}

        def stage(name, sec=1.6):
            d = seg(sec)
            log = d.get('log') or []
            saves = d.get('saves') or []
            spE = [x['spE'] for x in log if isinstance(x.get('spE'), (int, float))]
            rn = [x['render'] for x in log if isinstance(x.get('render'), (int, float))]
            tail = log[-max(1, len(log) // 3):]
            mism = sum(1 for x in tail
                       if isinstance(x.get('spE'), (int, float))
                       and isinstance(x.get('render'), (int, float))
                       and abs(x['spE'] - x['render']) > 1e-6)
            saved = sum(1 for s in saves if s.get('ch'))
            a = ab()
            print('   [%-26s] 帧%3d render %s→%s | sp@entry %s→%s | 存档改动 %d/%d 次'
                  ' | 末段 sp≠render %d/%d | pin %s | wdv %s'
                  % (name, len(log),
                     min(rn) if rn else None, max(rn) if rn else None,
                     min(spE) if spE else None, max(spE) if spE else None,
                     saved, len(saves), mism, len(tail),
                     d.get('pin'), d.get('wdv')))
            if isinstance(a, dict) and a.get('B'):
                print('       A/B: 对照 %s→%s(%s) | 目标 %s→%s ⇒ %s | hookOwn=%s'
                      % (a['A']['before'], a['A']['after'],
                         'PASS' if a['A']['pass'] else 'FAIL',
                         a['B']['before'], a['B']['after'],
                         '**BLOCKED**' if a['B']['blocked'] else '跟随',
                         a.get('hookOwn')))
            return {'n': len(log), 'render': [min(rn) if rn else None, max(rn) if rn else None],
                    'sp': [min(spE) if spE else None, max(spE) if spE else None],
                    'savedChanged': [saved, len(saves)], 'mism': [mism, len(tail)],
                    'pin': d.get('pin'), 'wdv': d.get('wdv'), 'ab': a,
                    'spW': d.get('spW')}

        def ramp(g, sec=2.6):
            """切到 g 之后**逐帧**记渲染值（看「冻结快照当淡入基准」是否造成可见漂移）。
            必须先 reset 再 play：reset 后第一帧就是新组的第一帧。"""
            jget(pg, RESET + '()')
            play(g)
            time.sleep(sec)
            d = jget(pg, "(function(){ var st=window.__sk; if(!st) return 'NO_SK';"
                         " return JSON.stringify({log:st.log.slice(-90)}); })()")
            log = (d or {}).get('log') or []
            rn = [x['render'] for x in log if isinstance(x.get('render'), (int, float))]
            sp = [x['spE'] for x in log if isinstance(x.get('spE'), (int, float))]
            cg = [x['cg'] for x in log]
            first = [round(v, 3) for v in rn[:20]]
            tail = max([abs(a - b) for a, b in zip(sp[-10:], rn[-10:])] or [0])
            print('   [ramp→%-6s] 帧%d cg=%s | 前 20 帧 render: %s'
                  % (g, len(log), cg[-1] if cg else None, first))
            print('   %-14s sp@entry 末值 %s | render 末值 %s | 末 10 帧 |sp-render| 最大 %.4f'
                  % ('', sp[-1] if sp else None, rn[-1] if rn else None, tail))
            return {'n': len(log), 'render_head': rn[:20], 'render_last': rn[-1] if rn else None,
                    'sp_last': sp[-1] if sp else None, 'cg': cg[-1] if cg else None,
                    'taildiv': tail}

        print('\n② S0 冷启动（未建 pin / 未切待机组）—— 阳性对照：跳过快照应**跟随**')
        play('idle')
        time.sleep(3.0)
        cg = jget(pg, "JSON.stringify({cg:(function(){var m=window.__l2ModelRef();"
                      " return m&&m.internalModel&&m.internalModel.motionManager.state.currentGroup;})()})")
        print('   当前组:', json.dumps(cg, ensure_ascii=False))
        out['s0'] = stage('S0 冷启动')
        if not out['s0']['ab'] or not out['s0']['ab']['A']['pass']:
            print('[INVALID] 阳性对照（A 组）不成立 ⇒ 方法无效，全部作废')
            return 2
        if out['s0']['ab']['B']['blocked']:
            print('[INVALID] 冷启动时目标索引**已被挡住** ⇒ 它早就在 skip 集里，a 段无法定位来源')
            return 2
        print('   对照 ramp（skip 集为空时切 idle3→idle）：渲染值应**恒 0**、sp 跟 render')
        play('idle3')
        time.sleep(1.2)
        out['s0ramp'] = ramp('idle', 2.6)

        print('\n③ S1 建 pin（`__l2CostumeById` toggle）→ 期望值=1、快照=1')
        tg = jget(pg, "(function(){ return JSON.stringify(window.__l2CostumeById(%s)); })()"
                  % json.dumps(PID))
        print('   →', json.dumps(tg, ensure_ascii=False))
        time.sleep(1.8)
        out['s1'] = stage('S1 pin 建立（idle）')

        print('\n④ S2 切 idle3（不含该参数曲线）⇒ `_writeDefaults` 把索引并进 skip 集（快照冻在 1）')
        play('idle3')
        time.sleep(1.8)
        out['s2'] = stage('S2 切 idle3（skip 已并）')

        print('\n⑤ S3 **探针删 pin**（隔离「唯一写者 = 快照钩子」）→ 回 idle，逐帧看渲染轨迹')
        dp = jget(pg, "(function(){ var pm=(window.__costumePinsByModel||{})[%s];"
                      " var had=pm?(pm[%s]!==undefined):false;"
                      " if(pm) delete pm[%s];"
                      " return JSON.stringify({had:had, left:pm?Object.keys(pm).length:null}); })()"
                    % (json.dumps(KEY), json.dumps(PID), json.dumps(PID)))
        print('   删除 pin →', json.dumps(dp, ensure_ascii=False))
        out['s3ramp'] = ramp('idle', 2.6)
        out['s3'] = stage('S3 删 pin 后（idle）')

        print('\n⑥ S4 再切 idle3 → 再测 A/B（持久性：切走再回来是否仍被挡）')
        play('idle3')
        time.sleep(1.6)
        out['s4'] = stage('S4 再切 idle3')

        print('\n⑦ S5 收回让渡：先在 **idle** 上取 trigger 坐标再真实点击'
              '（idle3 下拖拽标记常出画，上一版就是在这里拿不到判定区）')
        play('idle')
        time.sleep(2.0)
        sti = jget(pg, "JSON.stringify(window.__stateTogglesInfo())")
        trig = None
        for it in (sti or []):
            if it.get('id') == PID:
                trig = it.get('trigger')
        so = jget(pg, "JSON.stringify(window.__L2_SCREENOF(%s))" % json.dumps(trig)) if trig else None
        if isinstance(so, dict) and so.get('box'):
            b = so['box']
            click = (SYNC_CLICK.replace('__KEY__', json.dumps(KEY))
                     .replace('__PID__', json.dumps(PID))
                     + '(%d,%d)' % (int((b[0] + b[2]) / 2), int((b[1] + b[3]) / 2)))
            res = jget(pg, click)
            print('   trigger=%r [click] dlog=%s pill=%r pin=%s'
                  % (trig, (res or {}).get('dlog'), (res or {}).get('pill'), (res or {}).get('pin')))
        else:
            print('   ⚠️ 仍无 trigger 判定区（trig=%r）⇒ 跳过点击，仅切待机组' % (trig,))
        time.sleep(1.8)
        out['s5'] = stage('S5 收回让渡后')

        print('\n' + '=' * 96)
        print('⑦ 结论')
        print('=' * 96)
        rows = [('S0 冷启动(阳性对照)', out['s0']), ('S1 建 pin', out['s1']),
                ('S2 切 idle3', out['s2']), ('S3 删 pin 后(idle)', out.get('s3')),
                ('S4 再切 idle3', out.get('s4')), ('S5 收回让渡后', out.get('s5'))]
        print('| 阶段 | 快照被挡（B 组） | 存档改动次数 | 末段 sp≠render |')
        print('|---|---|---|---|')
        for name, s in rows:
            ab_ = (s or {}).get('ab') or {}
            print('| %s | %s | %s/%s | %s/%s |'
                  % (name,
                     ('**BLOCKED**' if ab_.get('B', {}).get('blocked') else '跟随')
                     if ab_ else 'n/a',
                     (s or {}).get('savedChanged', ['-', '-'])[0],
                     (s or {}).get('savedChanged', ['-', '-'])[1],
                     (s or {}).get('mism', ['-', '-'])[0],
                     (s or {}).get('mism', ['-', '-'])[1]))

        blocked_after = [n for n, s in rows[2:]
                         if ((s or {}).get('ab') or {}).get('B', {}).get('blocked')]
        print('\n  建 pin 后所有阶段仍被挡住：%s' % (blocked_after or '无'))
        print('  ⇒ %s' % ('**永久挡住已成立**（同型于 §320）'
                          if len(blocked_after) == len(rows[2:])
                          else '未在所有阶段挡住 ⇒ 逐阶段看表'))
        print('\n  存档写入样本（最后 12 次 sp 值，Proxy）：')
        for name, s in rows:
            print('     %-22s %s' % (name, (s or {}).get('spW')))

        print('\n  ramp 对照（切 idle 后前 20 帧渲染值）：')
        for k, lab in (('s0ramp', '对照：skip 空'), ('s3ramp', 'skip 已并（pin 已删）')):
            r = out.get(k) or {}
            print('     %-22s %s （末值 %s，sp 末值 %s，末 10 帧|Δ| %s）'
                  % (lab, r.get('render_head'), r.get('render_last'),
                     r.get('sp_last'), r.get('taildiv')))

        p = os.path.join(ROOT, '.diag', 'wdvskip_persist.json')
        with open(p, 'w', encoding='utf-8') as f:
            json.dump(out, f, ensure_ascii=False, indent=1)
        print('\n落盘 →', p)
        return 0
    finally:
        try:
            pg.close()
        except Exception:
            pass
        time.sleep(0.8)


if __name__ == '__main__':
    sys.exit(main())
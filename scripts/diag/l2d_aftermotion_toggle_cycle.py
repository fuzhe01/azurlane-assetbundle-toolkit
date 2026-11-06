# -*- coding: utf-8 -*-
r"""②-d 补判据：`pin` 被 `toggleState` 收回后，值到底是**卡住**还是**正常切换**。

## 为什么必须补这一测量
上一版（`l2d_aftermotion_snapshot_risk.py`）在 d 段拿到：
```
d1  pin=1  值=1 sp=1
d2  真实点 trigger 判定区  dlog=0  pill='脱鞋 / 穿鞋 ▸ on'  pin=None  pins={}  值=1 sp=1
d3  再播 idle（曲线里 ShoseOff 恒 0）  值=1 sp=1（min=1, max=1）
```
只看这三行会得出「pin 删了、快照留着 1 ⇒ 值卡死」的结论。**但那不是唯一解释**：
pill 是 `▸ on`（① `toggleState` 分支，见 §28.4），说明状态机把该参数接管到 on 档
并每帧写 1 —— **值=1 可能是状态机的合法结果**，与快照是否卡住无关。

分不清「卡住」与「合法状态」的判据是**没区分力**的，必须补：
- **连点往返**（§30.5 三态参数）：三态 `ShoseOff`（min=-1/def=0/max=1）正确序列是 `def → max → def`
  ⇒ 若第二次点击能回到 0，说明不是卡住；若两次都停在 1，才是卡。
- 读 `__stateTogglesInfo()` 的 `on` / `owned` / `offV`，把「状态机此刻认为该显示什么」拿出来对账
  —— 只有这样才分得清「值错了」与「值对但别有用心」。

## 判据（三条，缺一没有区分力）
1. **连点 4 次**看往返序列（应 `0,1,0,1` 或 `0,1,0`，**不允许恒 1**）
2. `__stateTogglesInfo()[ShoseOff].on` 与实测值一致（状态机私有审视的档位）
3. **快照跟随性**：每帧记录 `render`（core.update 之后）与 `sp`（`_savedParameters[ix]`）
   —— 若 `sp` 落后于 `render` 超过 3 帧仍不追平 ⇒ 快照没跟上 ⇒ `_wdvSkipIdx` 在拦
   （这是 `_wdvSkipIdx` 与新落点**是否打架**的唯一直测判据）

用法：`py -3 scripts/diag/l2d_aftermotion_toggle_cycle.py ougen_8 ShoseOff`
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

# 逐帧记录 render / sp / pin（不读几何，只读参数，开销最小）
INSTR = r"""(function(cfg){
  try{
    var m=(window.__l2ModelRef&&window.__l2ModelRef())||null;
    if(!m||!m.internalModel) return JSON.stringify({err:'NO_MODEL'});
    var im=m.internalModel, core=im.coreModel;
    var N=core.getParameterCount();
    var IX=core.getParameterIndex(cfg.pid);
    if(!(IX>=0 && IX<N)) return JSON.stringify({err:'NO_IX', IX:IX, N:N});
    var st={core:core, IX:IX, pid:cfg.pid, key:cfg.key, log:[], frames:0, MAXF:600};
    window.__cy=st;
    var upd0=core.update.bind(core);
    core.update=function(){
      var sp=null; try{ sp=+core._savedParameters[IX]; }catch(e){}
      var r=upd0();
      var pin=null;
      try{ var pm=(window.__costumePinsByModel||{})[cfg.key]||{};
           pin=(pm[cfg.pid]===undefined?null:+pm[cfg.pid]); }catch(e){}
      var sti=(window.__stateTogglesInfo?window.__stateTogglesInfo():[]);
      var row=null;
      for(var i=0;i<sti.length;i++){ if(sti[i].id===cfg.pid){ row=sti[i]; break; } }
      st.log.push({f:st.frames, sp:sp,
                   render:+core.getParameterValueByIndex(IX),
                   end:null, pin:pin,
                   on:(row?row.on:null), owned:(row?row.owned:false),
                   curveSkip:(window.__l2PinsSkipIdleCurve||0)});
      if(st.log.length>st.MAXF) st.log.shift();
      st.frames++;
      return r;
    };
    var lp0=core.loadParameters.bind(core);
    core.loadParameters=function(){
      var r=lp0();
      var last=st.log[st.log.length-1];
      if(last) last.end=+core.getParameterValueByIndex(IX);
      return r;
    };
    return JSON.stringify({ok:true, IX:IX, N:N,
      def:+core.getParameterDefaultValue(IX),
      lo:+core.getParameterMinimumValue(IX), hi:+core.getParameterMaximumValue(IX)});
  }catch(e){ return JSON.stringify({err:''+(e&&e.message||e)}); }
})(__CFG__)"""

RESET = r"""(function(t){ var st=window.__cy; if(!st) return 'NO_CY';
  st.log=[]; st.frames=0; st.tag=String(t||''); return 'ok';})"""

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


def jget(pg, e):
    return jload(pg.ev(e))


def main():
    print('=' * 96)
    print('②-d 补判据：pin 被 toggleState 收回后，是「卡住」还是「状态机合法档位」（%s/%s）'
          % (KEY, PID))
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
    pg = Page(9468, os.path.join(ROOT, '.diag', 'chrome_cy_%d' % os.getpid()),
              '%s?ship=%s&_t=%d' % (BASE, KEY, int(time.time() * 1000)), (1400, 1000),
              gpu=True, keepalive=True)
    try:
        for _ in range(90):
            if pg.ev("(function(){ return (window.__l2ModelRef&&window.__l2ModelRef()"
                     " && window.__l2play && window.__stateTogglesInfo) ? 1 : 0; })()") == 1:
                break
            time.sleep(1.0)
        r = jget(pg, INSTR.replace('__CFG__', cfgj))
        print('① 装针:', json.dumps(r, ensure_ascii=False))
        if not isinstance(r, dict) or not r.get('ok'):
            return 2
        pg.detach_frames(12)
        try:
            print('   帧率 %.1f fps（cost=%sms）'
                  % (pg.require_frames(2.0), pg.last_gate.get('cost')))
        except RuntimeError as ex:
            print('   帧率闸门红（环境问题，继续）：%s' % str(ex)[:120])

        def play(g):
            return pg.ev("(function(){ try{ var s=document.getElementById('l2Motion');"
                         " if(s) s.value=%s; window.__l2play(%s); return 1; }"
                         "catch(e){ return 'ERR:'+e; } })()"
                         % (json.dumps(g), json.dumps(g)))

        def coords():
            sti = jget(pg, "JSON.stringify(window.__stateTogglesInfo?window.__stateTogglesInfo():[])")
            trig = None
            for it in (sti or []):
                if it.get('id') == PID:
                    trig = it.get('trigger')
            if not trig:
                return None, None, sti
            so = jget(pg, "JSON.stringify(window.__L2_SCREENOF(%s))" % json.dumps(trig))
            if not isinstance(so, dict) or so.get('box') is None:
                return None, None, sti
            b = so['box']
            return (int((b[0] + b[2]) / 2), int((b[1] + b[3]) / 2)), trig, sti

        print('\n② 稳几何：播 idle 等 3s')
        play('idle')
        time.sleep(3.0)
        pt, trig, sti = coords()
        print('   trigger=%r 判定区中心=%s' % (trig, pt))
        if pt is None:
            print('[INVALID] 无判定区 ⇒ 本问不可测')
            return 2
        for it in (sti or []):
            if it.get('id') == PID:
                print('   __stateTogglesInfo 初值:', json.dumps(it, ensure_ascii=False))

        def seg(tag, sec=1.8):
            jget(pg, "(%s)(%s)" % (RESET, json.dumps(tag)))
            time.sleep(sec)
            d = jget(pg, "(function(){ var st=window.__cy; if(!st) return 'NO_CY';"
                         " return JSON.stringify(st.log); })()")
            return d if isinstance(d, list) else []

        def brief(log, tag):
            if not log:
                print('     [%s] 无帧' % tag)
                return None
            ren = [x['render'] for x in log if isinstance(x.get('render'), (int, float))]
            sp = [x['sp'] for x in log if isinstance(x.get('sp'), (int, float))]
            end = [x['end'] for x in log if isinstance(x.get('end'), (int, float))]
            pin = [x['pin'] for x in log]
            onv = [x['on'] for x in log]
            owned = [x['owned'] for x in log]
            # 快照跟随性：render 稳定后的末 1/3 窗口里 sp 与 render 是否同值
            tail = log[-max(1, len(log) // 3):]
            mism = sum(1 for x in tail
                       if isinstance(x.get('sp'), (int, float))
                       and isinstance(x.get('render'), (int, float))
                       and abs(x['sp'] - x['render']) > 1e-6)
            print('     [%-22s] %d帧 render %s→%s | sp %s→%s | end末 %s | pin %s→%s'
                  ' | on %s | owned %s | 末段 sp≠render %d/%d 帧'
                  % (tag, len(log), ren[0] if ren else None, ren[-1] if ren else None,
                     sp[0] if sp else None, sp[-1] if sp else None,
                     end[-1] if end else None, pin[0], pin[-1],
                     onv[-1], owned[-1], mism, len(tail)))
            return {'n': len(log), 'render': [ren[0], ren[-1]], 'sp': [sp[0], sp[-1]],
                    'end': end[-1] if end else None, 'pin': [pin[0], pin[-1]],
                    'on': onv[-1], 'owned': owned[-1], 'mism': [mism, len(tail)]}

        # ===== 用产品出口建 pin（进快照）=====
        print('\n③ 用产品出口 `__l2CostumeById` 建 pin（这是 ② 分支的等价入口）')
        tg = jget(pg, "(function(){ return JSON.stringify(window.__l2CostumeById(%s)); })()"
                  % json.dumps(PID))
        print('   →', json.dumps(tg, ensure_ascii=False))
        time.sleep(1.6)
        s1 = brief(seg('pin-on'), 'pin-on')

        # ===== 真实点 trigger 判定区 ⇒ toggleState 收回让渡 =====
        print('\n④ 真实点 trigger 判定区（`toggleState` 收回让渡 + 清 pins）⇒ 连点 4 次看往返')
        cyc = []
        for i in range(4):
            res = jget(pg, SYNC_CLICK + '(%d,%d)' % pt)
            print('   [click %d] dlog=%s pill=%r' % (i, (res or {}).get('dlog'), (res or {}).get('pill')))
            time.sleep(1.7)
            s = brief(seg('cycle%d' % i), 'cycle%d' % i)
            cyc.append(s)
        out = {'instr': r, 'pin_on': s1, 'cycles': cyc, 'trigger': trig}

        print('\n⑤ 判据')
        ser = [c['render'][1] if c and c['render'] else None for c in cyc]
        print('   连点 4 次末值序列 =', ser, '（三态参数正确形态：0→1→0→1，**不允许恒 1**）')
        flat1 = all(v == 1 for v in ser if v is not None)
        print('   是否恒 1（= 疑似卡住）:', flat1)
        mism = [c['mism'] for c in cyc if c]
        print('   末段 sp≠render 帧数/总帧:', mism)
        print('   ⇒ 快照跟随：末段 sp 与 render 全同值 ⇒ `_wdvSkipIdx` 未拦该参数')

        # ===== 付一个更强的因果判据：pin 删掉后立刻读 sp 是否跟随曲线 =====
        print('\n⑥ 快照跟随（`_wdvSkipIdx` 是否拦该参数）—— 播含恒 0 曲线的 idle，看 sp 追不追 render')
        play('idle')
        s6 = brief(seg('idle-after-cycles'), 'idle-after-cycles')
        out['idle_after'] = s6
        play('idle3')
        s7 = brief(seg('idle3-noCurve'), 'idle3-noCurve')
        out['idle3'] = s7

        p = os.path.join(ROOT, '.diag', 'toggle_cycle.json')
        with open(p, 'w', encoding='utf-8') as f:
            json.dump(out, f, ensure_ascii=False)
        print('\n   落盘 →', p)
        return 0
    finally:
        try:
            pg.close()
        except Exception:
            pass
        time.sleep(0.6)


if __name__ == '__main__':
    sys.exit(main())

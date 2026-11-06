# -*- coding: utf-8 -*-
r"""§321-A/B：`stateTick` 的装扮 pin 直写（LOW ticker，写 core + 直写快照）是否已冗余。

## 背景（已确认事实，本脚本只负责取数）
```
§311  主裁决点挪到 afterMotionUpdate（在 vendor 的 saveParameters 之前）
§319  外部值源改为「提供值」，stateApply 统一入队
§320  costumeToggle 里的 _wdvSkipIdx.add(ix) 已删
§321  加了 ?nostatepin=1 开关（出口 window.__l2NoStatePin()）
```
三个装扮 pin 写入者：stateApply(P_COSTUME=40) / `_wdvSkipIdx` 钩子 / `__statePinTick`(LOW)。
本脚本回答：**第 3 个（stateTick）关掉之后，pin 是否仍然成立** ⇒ 若成立即可删。

## 判据（三组，缺一没有区分力）
1. **pin 能建**：`__l2CostumeById(pid)`（是 toggle）之后 `__costumePinsByModel[key][pid]` 有新值；
   且画面侧真值（render）落到 pin 值。
2. **连点往返末值序列** = `1,0,1,0`（三态参数 `-1/0/1` 的正确形态；恒 1 = 卡住）。
3. **末段 `sp≠render` ≈ 0**：`_savedParameters[ix]` 跟随渲染值 ⇒ `_wdvSkipIdx` 没拦它。

## 仪器自检（必做，否则「全绿」无区分力）
- `window.__l2NoStatePin()` 必须**按模式**返回 false / true。若两模式都 false ⇒ URL 后缀没生效，
  B 组其实是 A 组的副本 ⇒ 直接 `[INVALID]`，不拿"两模式一样"当结论。
- ticker 清单里必须能看见 `__statePinTick` 注册在 LOW（=A 组里它**实际存在**）。
  B 组它仍在 ticker 上（只是内部整块跳过）——这一点由 ③ 的写者记账复核。
- `require_frames` 给帧率；SwiftShader 会给假红，本脚本固定 `gpu=True`。

用法：
```
py -3 scripts/diag/l2d_statepin_redundant_ab.py ougen_8 ShoseOff
py -3 scripts/diag/l2d_statepin_redundant_ab.py ougen_8 ShoseOff --only B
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

ARGS = [a for a in sys.argv[1:]]
POS = [a for a in ARGS if not a.startswith('--')]
KEY = POS[0] if POS else 'ougen_8'
PID = POS[1] if len(POS) > 1 else 'ShoseOff'
ONLY = None
for i, a in enumerate(ARGS):
    if a == '--only' and i + 1 < len(ARGS):
        ONLY = ARGS[i + 1].upper()
BASE = os.environ.get('GALLERY_URL') or 'http://127.0.0.1:8778/gallery_v2/index.html'

MODES = [('A 默认', ''), ('B ?nostatepin=1', '&nostatepin=1')]
if ONLY:
    MODES = [m for m in MODES if m[0].startswith(ONLY)]

INSTR = r"""(function(cfg){
  try{
    var m=(window.__l2ModelRef&&window.__l2ModelRef())||null;
    if(!m||!m.internalModel) return JSON.stringify({err:'NO_MODEL'});
    var im=m.internalModel, core=im.coreModel;
    var N=core.getParameterCount();
    var IX=core.getParameterIndex(cfg.pid);
    if(!(IX>=0 && IX<N)) return JSON.stringify({err:'NO_IX', IX:IX, N:N});
    var st={core:core, IX:IX, pid:cfg.pid, key:cfg.key, log:[], frames:0, MAXF:900};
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
      var cg=null;
      try{ cg=(im.motionManager&&im.motionManager.state)?im.motionManager.state.currentGroup:null; }catch(e){}
      st.log.push({f:st.frames, sp:sp, render:+core.getParameterValueByIndex(IX),
                   pin:pin, on:(row?row.on:null), owned:(row?row.owned:false), cg:cg});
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
  st.log=[]; st.frames=0; return 'ok';})"""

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

TICKER_INV = r"""(function(){
  try{
    var tk=(window.__l2Ticker&&window.__l2Ticker())||null;
    if(!tk) return 'NO_TICKER';
    var out=[], n=0, cur=tk._head;
    while(cur && n<200){
      var fn=cur.fn||cur._fn;
      var src=''; try{ src=String(fn).replace(/\s+/g,' ').slice(0,60); }catch(e){}
      out.push({prio:(cur.priority===undefined?null:cur.priority), src:src});
      cur=cur.next; n++;
    }
    return JSON.stringify(out);
  }catch(e){ return 'ERR:'+e; }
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


def brief(log, tag):
    if not log:
        print('       [%-18s] 无帧' % tag)
        return None
    ren = [x['render'] for x in log if isinstance(x.get('render'), (int, float))]
    sp = [x['sp'] for x in log if isinstance(x.get('sp'), (int, float))]
    end = [x['end'] for x in log if isinstance(x.get('end'), (int, float))]
    pin = [x.get('pin') for x in log]
    onv = [x.get('on') for x in log]
    cg = [x.get('cg') for x in log]
    tail = log[-max(1, len(log) // 3):]
    mism = sum(1 for x in tail
               if isinstance(x.get('sp'), (int, float))
               and isinstance(x.get('render'), (int, float))
               and abs(x['sp'] - x['render']) > 1e-6)
    print('       [%-18s] %3d帧 render %s→%s | sp %s→%s | end %s | pin %s→%s | on %s | cg %s'
          ' | 末段 sp≠render %d/%d'
          % (tag, len(log), ren[0] if ren else None, ren[-1] if ren else None,
             sp[0] if sp else None, sp[-1] if sp else None,
             end[-1] if end else None, pin[0], pin[-1], onv[-1], cg[-1], mism, len(tail)))
    return {'n': len(log), 'render': [ren[0], ren[-1]], 'sp': [sp[0], sp[-1]],
            'end': end[-1] if end else None, 'pin': [pin[0], pin[-1]],
            'on': onv[-1], 'mism': [mism, len(tail)], 'cg': cg[-1]}


def run_mode(idx, tag, suffix):
    print('\n' + '=' * 96)
    print('模式 %s   suffix=%r' % (tag, suffix))
    print('=' * 96)
    url = '%s?ship=%s&_t=%d%s' % (BASE, KEY, int(time.time() * 1000), suffix)
    cfgj = json.dumps({'pid': PID, 'key': KEY})
    pg = Page(9471 + idx, os.path.join(ROOT, '.diag', 'chrome_sp_%d_%d' % (os.getpid(), idx)),
              url, (1400, 1000), gpu=True, keepalive=True)
    out = {'tag': tag, 'suffix': suffix}
    try:
        ok = 0
        for _ in range(90):
            ok = pg.ev("(function(){ return (window.__l2ModelRef&&window.__l2ModelRef()"
                       " && window.__l2play && typeof window.__stateTogglesInfo==='function') ? 1 : 0; })()")
            if ok == 1:
                break
            time.sleep(1.0)
        if ok != 1:
            print('  [INVALID] 模型未就绪')
            return None

        # ---- 仪器自检 #1：开关是否真的按模式生效 ----
        nsp = jget(pg, "JSON.stringify({noStatePin:(window.__l2NoStatePin?window.__l2NoStatePin():null),"
                       " unify:(window.__l2Unify?window.__l2Unify():null),"
                       " commitTotal:(window.__l2CommitTotal||0)})")
        print('  开关状态:', json.dumps(nsp, ensure_ascii=False))
        want_nsp = ('nostatepin=1' in suffix)
        if bool(nsp.get('noStatePin')) != want_nsp:
            print('  [INVALID] __l2NoStatePin()=%r 与期望 %r 不符 ⇒ URL 后缀未生效，本组作废'
                  % (nsp.get('noStatePin'), want_nsp))
            return None
        out['switches'] = nsp

        inv = jget(pg, TICKER_INV)
        if isinstance(inv, list):
            lows = [x for x in inv if x.get('prio') == -25]
            print('  ticker 回调 %d 个，LOW(-25) 槽 %d 个：' % (len(inv), len(lows)))
            for x in lows:
                print('     prio=%s src=%s' % (x.get('prio'), x.get('src')))
            out['ticker_low'] = lows
        else:
            print('  ticker 清单不可读：', inv)

        pg.detach_frames(12)
        try:
            print('  帧率 %.1f fps（cost=%sms）' % (pg.require_frames(2.0), pg.last_gate.get('cost')))
        except RuntimeError as ex:
            print('  帧率闸门红（环境，继续）：%s' % str(ex)[:110])

        r = jget(pg, INSTR.replace('__CFG__', cfgj))
        print('  ① 装针:', json.dumps(r, ensure_ascii=False))
        if not isinstance(r, dict) or not r.get('ok'):
            return None
        out['instr'] = r

        def play(g):
            return pg.ev("(function(){ try{ var s=document.getElementById('l2Motion');"
                         " if(s) s.value=%s; window.__l2play(%s); return 1; }"
                         "catch(e){ return 'ERR:'+e; } })()"
                         % (json.dumps(g), json.dumps(g)))

        def seg(tag2, sec=1.8):
            # ⚠️ 必须**调用** RESET（把函数表达式当语句发过去 = 从不执行 ⇒ 窗口跨段累积）
            jget(pg, RESET + '(0)')
            time.sleep(sec)
            d = jget(pg, "(function(){ var st=window.__cy; if(!st) return 'NO_CY';"
                         " return JSON.stringify(st.log); })()")
            return d if isinstance(d, list) else []

        print('\n  ② 稳几何：播 idle 等 3s')
        play('idle')
        time.sleep(3.0)
        sti = jget(pg, "JSON.stringify(window.__stateTogglesInfo())")
        trig = None
        for it in (sti or []):
            if it.get('id') == PID:
                trig = it.get('trigger')
                print('     __stateTogglesInfo:', json.dumps(it, ensure_ascii=False)[:220])
        so = jget(pg, "JSON.stringify(window.__L2_SCREENOF(%s))" % json.dumps(trig)) if trig else None
        if not isinstance(so, dict) or so.get('box') is None:
            print('  [INVALID] 无 trigger 判定区 ⇒ 连点不可测')
            return None
        b = so['box']
        pt = (int((b[0] + b[2]) / 2), int((b[1] + b[3]) / 2))
        print('     trigger=%r 中心=%s' % (trig, pt))
        out['trigger'] = trig

        print('\n  ③ 用产品出口 `__l2CostumeById`（toggle）建 pin')
        tg = jget(pg, "(function(){ return JSON.stringify(window.__l2CostumeById(%s)); })()"
                  % json.dumps(PID))
        print('     →', json.dumps(tg, ensure_ascii=False))
        time.sleep(1.6)
        pins = jget(pg, "JSON.stringify(((window.__costumePinsByModel||{})[%s])||{})"
                    % json.dumps(KEY))
        built = isinstance(pins, dict) and pins.get(PID) is not None
        print('     __costumePinsByModel[%s][%s] = %s ⇒ pin 建=%s'
              % (KEY, PID, (pins or {}).get(PID), built))
        out['pin_built'] = built
        out['pin_value'] = (pins or {}).get(PID)
        out['pin_on'] = brief(seg('pin-on'), 'pin-on')

        print('\n  ④ 真实点 trigger 判定区（toggleState 收回让渡）⇒ 连点 4 次')
        cyc = []
        for i in range(4):
            res = jget(pg, SYNC_CLICK + '(%d,%d)' % pt)
            print('     [click %d] dlog=%s pill=%r'
                  % (i, (res or {}).get('dlog'), (res or {}).get('pill')))
            time.sleep(1.7)
            cyc.append(brief(seg('cycle%d' % i), 'cycle%d' % i))
        out['cycles'] = cyc

        print('\n  ⑤ 回 idle / 切 idle3（看值是否被曲线或状态机拉走）')
        play('idle')
        out['idle_after'] = brief(seg('idle-after'), 'idle-after')
        play('idle3')
        out['idle3'] = brief(seg('idle3'), 'idle3')
        play('idle')
        time.sleep(1.2)
        out['idle_back'] = brief(seg('idle-back'), 'idle-back')

        seq = [c['render'][1] if c and c['render'] else None for c in cyc]
        mism = [c['mism'] for c in cyc if c]
        print('\n  ⑥ 本模式判据')
        print('     pin 建: %s（值 %s）' % (built, (pins or {}).get(PID)))
        print('     连点末值序列 = %s （正确 1,0,1,0；恒 1 = 卡住）' % (seq,))
        print('     末段 sp≠render 帧数 = %s （全 0 ⇒ 快照跟随渲染）' % (mism,))
        out['seq'] = seq
        out['mism'] = mism
        return out
    finally:
        try:
            pg.close()
        except Exception:
            pass
        time.sleep(0.8)


def main():
    print('=' * 96)
    print('§321-A/B：关掉 stateTick 直写（?nostatepin=1）后 pin 是否仍成立 —— %s / %s' % (KEY, PID))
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

    results = {}
    for i, (tag, sfx) in enumerate(MODES):
        r = run_mode(i, tag, sfx)
        if r:
            results[tag] = r

    print('\n' + '=' * 96)
    print('汇总')
    print('=' * 96)
    print('| 模式 | __l2NoStatePin | pin 建 | 连点末值序列 | 末段 sp≠render | pin-on render | idle-after |')
    print('|---|---|---|---|---|---|---|')
    for tag, _ in MODES:
        r = results.get(tag)
        if not r:
            print('| %s | INVALID | - | - | - | - | - |' % tag)
            continue
        print('| %s | %s | %s | %s | %s | %s | %s |'
              % (tag, r.get('switches', {}).get('noStatePin'), r.get('pin_built'),
                 r.get('seq'), r.get('mism'),
                 (r.get('pin_on') or {}).get('render'),
                 (r.get('idle_after') or {}).get('render')))
    if len(results) < len(MODES):
        print('\n⚠️ 有模式 INVALID ⇒ 不能下「两模式一致」的结论')
        return 2

    ok_all = True
    for tag, r in results.items():
        good = (r.get('pin_built')
                and r.get('seq') == [1, 0, 1, 0]
                and all(m[0] == 0 for m in (r.get('mism') or [])))
        print('  %-18s 三条判据全绿: %s' % (tag, good))
        ok_all = ok_all and good
    print('\n结论：%s' % ('两模式判据一致且全绿 ⇒ stateTick 直写冗余'
                        if ok_all else 'B 组未全绿 ⇒ **不可删**（先按上表定位）'))

    p = os.path.join(ROOT, '.diag', 'statepin_ab.json')
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(results, f, ensure_ascii=False, indent=1)
    print('\n落盘 →', p)
    return 0 if ok_all else 3


if __name__ == '__main__':
    sys.exit(main())
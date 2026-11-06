# -*- coding: utf-8 -*-
r"""直测「快照有没有跟随渲染值」：用 Proxy 拦截 `core._savedParameters` 的每一次写。

## 为什么必须用 Proxy
`_wdvSkipIdx` 是 `renderLive2D` 里的 `let`（`index.html:2600`），**没挂 window**，
外面读不到它。只能靠行为判据。而行为判据在这一轮已经出现过**互相矛盾**的读数：
```
pin-on            : sp 0 → 1     （像是「进了快照」）
真实点 trigger 后  : render=0 但 sp 恒 1、end=1、末段 sp≠render 7/7 帧
                     （像是「没进快照」）
```
两种解释都成立，靠猜会得出相反结论 ⇒ 必须拿到**写入现场**：
把 `core._savedParameters` 换成 `Proxy`，记下每一笔 `[索引, 旧值, 新值, 调用栈来源]`。
于是能直接回答：
1. afterMotionUpdate 落点下，我们的写入**到底有没有**进快照？
2. 若没进，是**谁**把它挡住的（`saveParameters` 钩子的「临时还原再存」是唯一嫌疑）。

## 判据（三条，每条都能单独把结论判死）
- **P1 进快照**：`__l2CostumeById` 建 pin 后，`_savedParameters[IX]` 出现 0→1 的写入。
- **P2 不跟随**：把状态切到 off（render=0）后，快照**仍然**是 1，且**没有** 1→0 的写入
  ⇒ 说明有东西把「当前值」挡在快照外。
- **P3 钩子嫌疑的正面证据**：拦截 `saveParameters` 调用次数与写入条数对账
  —— 若 saveParameters 每帧都调、却**一条都不写**该索引 ⇒ 钩子的「临时还原」生效了
  （那就是 `_wdvSkipIdx` 在拦它）。

用法：`py -3 scripts/diag/l2d_snapshot_proxy.py ougen_8 ShoseOff`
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

# Proxy 拦截快照的每一笔写 + 统计 saveParameters 调用次数
INSTR = r"""(function(cfg){
  try{
    var m=(window.__l2ModelRef&&window.__l2ModelRef())||null;
    if(!m||!m.internalModel) return JSON.stringify({err:'NO_MODEL'});
    var im=m.internalModel, core=im.coreModel;
    var N=core.getParameterCount();
    var IX=core.getParameterIndex(cfg.pid);
    if(!(IX>=0 && IX<N)) return JSON.stringify({err:'NO_IX', IX:IX, N:N});

    var st={core:core, IX:IX, pid:cfg.pid, key:cfg.key,
            writes:[], saveCalls:0, updCount:0, MAXW:800};
    window.__sp=st;

    /* ---- Proxy 拦 _savedParameters ---- */
    /* ⚠️ 必须保持它是「能用下标读、`length` 正确、`set` 后原值生效」的数组语义：
       vendor 的 `saveParameters` 用 `this._savedParameters[i] = v` 写、`push` 补长；
       `loadParameters` 用 `this._savedParameters[i]` 读。两者都必须照旧работать。 */
    var raw=core._savedParameters;
    if(raw && !raw.__proxied){
      var arr=raw;
      var px=new Proxy(arr, {
        set:function(t,k,v){
          if(typeof k==='string' && k!=='' && +k>=0){
            var ix=+k, old=t[ix];
            if(old===undefined || old!==v){
              if(st.writes.length<st.MAXW){
                st.writes.push({ix:ix, old:old, nv:v, t:Math.round(performance.now()),
                                upd:st.updCount});
              }
            }
          }
          t[k]=v; return true; }
      });
      try{ Object.defineProperty(px,'__proxied',{value:1,enumerable:false}); }catch(e){}
      /* push 走 Proxy 的 set（k='length'）也会被拦，但只在「索引越界」时发生，
         那种新槽位 old===undefined ⇒ 记录会带上 old=undefined，判读时按「新建槽」处理。 */
      core._savedParameters=px;
    }

    /* ---- 统计 saveParameters 调用（不替换原逻辑，只计数） ---- */
    var sp0=core.saveParameters.bind(core);
    core.saveParameters=function(){
      st.saveCalls++;
      return sp0();
    };

    /* ---- 每帧计数（判断「几帧 / 几次 save」的对账口径） ---- */
    var upd0=core.update.bind(core);
    core.update=function(){ st.updCount++; return upd0(); };

    return JSON.stringify({ok:true, IX:IX, N:N, len:core._savedParameters.length,
      proxied:!!(core._savedParameters && core._savedParameters.__proxied),
      saveParamsOwn:Object.prototype.hasOwnProperty.call(core,'saveParameters')});
  }catch(e){ return JSON.stringify({err:''+(e&&e.message||e)}); }
})(__CFG__)"""

RESET = r"""(function(t){ var st=window.__sp; if(!st) return 'NO_SP';
  st.writes=[]; st.saveCalls=0; st.updCount=0; st.tag=String(t||''); return 'ok';})"""

DUMP = r"""(function(){
  var st=window.__sp; if(!st) return 'NO_SP';
  var core=st.core;
  var cur=null; try{ cur=+core._savedParameters[st.IX]; }catch(e){}
  var ren=null; try{ ren=+core.getParameterValueByIndex(st.IX); }catch(e){}
  /* 只回传「目标索引」的写入 + 汇总，避免整表回传 */
  var mine=st.writes.filter(function(w){ return w.ix===st.IX; });
  var all=st.writes.length;
  return JSON.stringify({tag:st.tag, saves:st.saveCalls, upds:st.updCount,
    spNow:cur, renderNow:ren,
    nMine:mine.length, mine:mine.slice(-24),
    nAll:all, allTail:st.writes.slice(-6)});})()"""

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
    print('快照写入直测（Proxy 拦 `_savedParameters`）：%s / %s' % (KEY, PID))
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
    pg = Page(9469, os.path.join(ROOT, '.diag', 'chrome_sp_%d' % os.getpid()),
              '%s?ship=%s&_t=%d' % (BASE, KEY, int(time.time() * 1000)), (1400, 1000),
              gpu=True, keepalive=True)
    out = {}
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
        if not r.get('proxied'):
            print('[INVALID] Proxy 没装上（快照数组可能已被替换/重建）')
            return 2
        pg.detach_frames(12)
        try:
            print('   帧率 %.1f fps（cost=%sms）'
                  % (pg.require_frames(2.0), pg.last_gate.get('cost')))
        except RuntimeError as ex:
            print('   帧率闸门红（环境，继续）：%s' % str(ex)[:110])

        def play(g):
            return pg.ev("(function(){ try{ var s=document.getElementById('l2Motion');"
                         " if(s) s.value=%s; window.__l2play(%s); return 1; }"
                         "catch(e){ return 'ERR:'+e; } })()"
                         % (json.dumps(g), json.dumps(g)))

        def seg(tag, sec):
            jget(pg, "(%s)(%s)" % (RESET, json.dumps(tag)))
            time.sleep(sec)
            return jget(pg, DUMP)

        def show(d, note=''):
            if not d:
                print('   [%s] 无数据' % note)
                return
            print('   [%-24s] save调用=%3d 帧=%3d | spNow=%s renderNow=%s'
                  % (d.get('tag'), d.get('saves'), d.get('upds'),
                     d.get('spNow'), d.get('renderNow')))
            print('   %-26s 该索引写入 %d 笔（全表 %d 笔）%s'
                  % ('', d.get('nMine'), d.get('nAll'), note))
            for w in (d.get('mine') or []):
                print('       写 ix=%s  %s → %s   (帧#%s)' % (w['ix'], w['old'], w['nv'], w['upd']))

        print('\n② 稳几何：播 idle 等 3s')
        play('idle')
        time.sleep(3.0)
        base = seg('baseline(idle,no-pin)', 2.2)
        show(base, '（无 pin 时，曲线每帧写 0，快照应也跟着 0）')
        out['base'] = base

        print('\n③ 用产品出口建 pin（on 档）—— P1：快照出现 0→1 的写入吗')
        tg = jget(pg, "(function(){ return JSON.stringify(window.__l2CostumeById(%s)); })()"
                  % json.dumps(PID))
        print('   __l2CostumeById →', json.dumps(tg, ensure_ascii=False))
        time.sleep(1.1)
        sp1 = seg('pin-on', 2.2)
        show(sp1, '（P1：若有 0→1 且 spNow=1 ⇒ 落点改动生效，值进快照）')
        out['pin_on'] = sp1

        print('\n④ 真实点 trigger 判定区切到 off —— P2：快照会出现 1→0 吗')
        sti = jget(pg, "JSON.stringify(window.__stateTogglesInfo?window.__stateTogglesInfo():[])")
        trig = None
        for it in (sti or []):
            if it.get('id') == PID:
                trig = it.get('trigger')
        so = jget(pg, "JSON.stringify(window.__L2_SCREENOF(%s))" % json.dumps(trig)) if trig else None
        if not isinstance(so, dict) or so.get('box') is None:
            print('[INVALID] 无判定区')
            return 2
        b = so['box']
        cx, cy = int((b[0] + b[2]) / 2), int((b[1] + b[3]) / 2)
        res = jget(pg, SYNC_CLICK + '(%d,%d)' % (cx, cy))
        print('   [click] dlog=%s pill=%r' % ((res or {}).get('dlog'), (res or {}).get('pill')))
        time.sleep(1.1)
        sp2 = seg('after-toggle-off', 2.4)
        show(sp2, '（P2：若 spNow 仍=1 且无 1→0 写入 ⇒ 快照没跟随渲染值）')
        out['off'] = sp2

        # 再播 idle（曲线恒 0）：看快照会不会被拉回 0
        play('idle')
        sp3 = seg('idle-after-off', 2.6)
        show(sp3, '（若 spNow 还是 1 ⇒ 快照被钉住；若 0 ⇒ 只是延迟一帧）')
        out['idle_after_off'] = sp3

        # 再播一个不含该参数曲线的待机组，排除「曲线」这个变量
        play('idle3')
        sp4 = seg('idle3(no-curve)', 2.6)
        show(sp4, '（idle3 无该参数曲线 ⇒ 只可能是钩子/落点决定的）')
        out['idle3'] = sp4

        print('\n' + '=' * 96)
        print('判读')
        print('=' * 96)
        p1 = sp1 or {}
        p2 = sp2 or {}
        p4 = sp4 or {}
        has0to1 = any((w['old'] == 0 and w['nv'] == 1) for w in (p1.get('mine') or []))
        has1to0 = any((w['old'] == 1 and w['nv'] == 0) for w in (p2.get('mine') or []))
        print('  P1 建 pin 时出现 0→1 的写入 :', has0to1)
        print('  P1 建 pin 后 spNow        :', p1.get('spNow'), '（应为 1）')
        print('  P2 切 off 时出现 1→0 的写入 :', has1to0)
        print('  P2 切 off 后 spNow/render :', p2.get('spNow'), '/', p2.get('renderNow'))
        print('  P3 saveParameters 调用数   :', p2.get('saves'), '次 / ', p2.get('upds'), '帧')
        print('     ⇒ 每帧都在调；该索引写入 %s 笔（= 是否被钩子挡在存档外的直接证据）'
              % p2.get('nMine'))
        print('  idle3（无曲线）后 spNow/render :', p4.get('spNow'), '/', p4.get('renderNow'))

        p = os.path.join(ROOT, '.diag', 'snapshot_proxy.json')
        with open(p, 'w', encoding='utf-8') as f:
            json.dump(out, f, ensure_ascii=False)
        print('\n  落盘 →', p)
        return 0
    finally:
        try:
            pg.close()
        except Exception:
            pass
        time.sleep(0.6)


if __name__ == '__main__':
    sys.exit(main())

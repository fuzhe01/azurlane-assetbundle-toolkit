#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""repro_reset_then_play.py — 复现「重置后播任意动作，符纸回来」

## 审核指出（audit-reset）
verify_reset_clears_talisman.py 三项全绿，但**不覆盖**：
「重置后只要播任意动作（touch_idle1 / idle2 / main_3），三个参数立刻回到 {1,1,1}」

## 根因（审核定位）
`:5599` 的 `_isWriter=hasOwnProperty(_ev, keyAct)` 对 `touch_drag8` 恒为真
⇒ `:5600` **无条件**写 `_seen[pn]=gen` 并把 `out[pn]=1`
⇒ 重置只清了 seen，writer 下一次就重建它。

## 本探针
贴满 → 重置（确认归零）→ 逐个播动作 → 读三个参数
"""
import json
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag')
sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

MODEL = 'feiteliekaer_4'
PARAMS = ['Param162', 'Param163', 'Param164']

CUT = ("(function(){var tb=[].slice.call(document.querySelectorAll('#mTabs .tab'))"
       ".filter(function(x){return x.dataset&&x.dataset.k==='live2d'&&!x.classList.contains('dis');})[0];"
       "if(!tb)return 'NO_TAB';if(tb.classList.contains('on'))return 'A';tb.click();return 'OK';})()")

READ = ("(function(){var m=window.__l2ModelRef&&window.__l2ModelRef();if(!m)return '{}';"
        "var core=m.internalModel.coreModel;var o={};"
        "['Param162','Param163','Param164'].forEach(function(p){"
        "var i=-1;try{i=core.getParameterIndex(p)}catch(e){}"
        "var v=null;try{if(i>=0)v=core.getParameterValueByIndex(i)}catch(e){}"
        "o[p]=(v==null?null:+v.toFixed(3));});"
        "o.g=String((m.internalModel.motionManager.state||{}).currentGroup||'');"
        "o.gen=(window.__l2StateHoldGen||0);"
        "return JSON.stringify(o);})()")

TAP = r"""(function(){
  var f=window.__L2_LOCALHITALL; if(typeof f!=='function') return 'NO_FN';
  var w=document.getElementById('l2wrap'); if(!w) return 'NO_WRAP';
  var r=w.getBoundingClientRect();
  var names=['TouchDrag6','TouchDrag7','TouchDrag8'];
  var pt=null, which=null;
  for(var iy=0; iy<=120 && !pt; iy++) for(var ix=0; ix<=180; ix++){
    var cx=r.left+r.width*ix/180, cy=r.top+r.height*iy/120;
    var h=null; try{ h=f(cx,cy); }catch(e){ continue; }
    if(!h||!h.length) continue;
    for(var k=0;k<h.length;k++){ if(names.indexOf(h[k])>=0){ pt={x:cx,y:cy}; which=h[k]; break; } }
    if(pt) break;
  }
  if(!pt) return 'NO_ZONE';
  var mk=function(t,b){return new PointerEvent(t,{bubbles:true,cancelable:true,
    clientX:pt.x,clientY:pt.y,pointerId:1,pointerType:'mouse',isPrimary:true,
    button:0,buttons:b,width:1,height:1,pressure:t==='pointerdown'?0.5:0});};
  w.dispatchEvent(mk('pointerdown',1));
  setTimeout(function(){ w.dispatchEvent(mk('pointerup',0)); },50);
  return which;
})()"""

RESET = r"""(function(){
  var btns=[].slice.call(document.querySelectorAll('button'));
  var b=btns.find(function(x){var t=(x.textContent||'').trim(); return t.indexOf('清存档')>=0 || t.indexOf('重置')>=0;});
  if(b){ b.click(); return 'CLICK:'+b.textContent.trim(); }
  return 'NO_BUTTON';
})()"""


def _kill():
    import subprocess
    cmd = ("Get-CimInstance Win32_Process -Filter \"Name='msedge.exe'\" | "
           "Where-Object { $_.CommandLine -match 'chrome_' } | "
           "ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }")
    subprocess.run(['powershell', '-NoProfile', '-Command', cmd], capture_output=True, timeout=30)


def rd(pg):
    try:
        st = pg.ev(READ)
        return json.loads(st) if isinstance(st, str) else {}
    except Exception:
        return {}


def show(tag, d):
    print('  %-24s %s  g=%s gen=%s' % (
        tag, {p: d.get(p) for p in PARAMS}, d.get('g'), d.get('gen')))


def main():
    acts = sys.argv[1:] or ['touch_idle1', 'idle2', 'main_3', 'idle1', 'home']
    _kill()
    time.sleep(3)
    import cdp_helper
    pg = cdp_helper.open_page(
        'http://127.0.0.1:8777/gallery_v2/index.html?ship=%s' % MODEL,
        win=(1400, 900), tag='rp')
    try:
        time.sleep(13)
        for _ in range(30):
            if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
                break
            time.sleep(0.5)
        time.sleep(14)

        print('=== ① 切 idle21 并贴满 ===')
        for _ in range(3):
            try:
                pg.ev("(function(){try{window.__l2play('idle21',3);}catch(e){}return 1})()")
            except Exception:
                pass
            time.sleep(2.0)
        for i in range(3):
            pg.ev(TAP)
            time.sleep(2.8)
        d = rd(pg)
        show('贴满', d)
        full = all((d.get(p) or 0) >= 0.99 for p in PARAMS)
        print('  贴满:', '✅' if full else '❌')

        print()
        print('=== ② 重置 ===')
        print('  ', pg.ev(RESET))
        time.sleep(2.5)
        d0 = rd(pg)
        show('重置后', d0)
        cleared = all((d0.get(p) or 0) < 0.01 for p in PARAMS)
        print('  清除:', '✅' if cleared else '❌')

        print()
        print('=== ③ 重置后逐个播动作（审核指出的窗口）===')
        bad = []
        for a in acts:
            try:
                pg.ev("(function(){try{window.__l2play(%s,3);}catch(e){}return 1})()" % json.dumps(a))
                time.sleep(2.6)
                dd = rd(pg)
            except Exception:
                print('  %-14s 探针断连' % a)
                break
            cur = {p: dd.get(p) for p in PARAMS}
            ok = all((cur.get(p) or 0) < 0.01 for p in PARAMS)
            print('  %-14s %s  %s' % (a, '✅ 仍为0' if ok else '❌ 复活', cur))
            if not ok:
                bad.append((a, cur))

        print()
        print('=== 结论 ===')
        if not cleared:
            print('  FAIL: 重置本身没清掉')
            return 1
        if bad:
            print('  FAIL: 重置后播动作，符纸复活 %d 次' % len(bad))
            for a, c in bad:
                print('    %-14s %s' % (a, c))
            return 1
        print('  PASS: 重置后播任何动作，符纸都不复活')
        return 0
    finally:
        try:
            cdp_helper.release_page(pg)
        except Exception:
            pass


if __name__ == '__main__':
    sys.exit(main())

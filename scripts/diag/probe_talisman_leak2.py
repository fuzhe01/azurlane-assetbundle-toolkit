#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""probe_talisman_leak2.py — 贴符纸后逐个动作验证参数保留（同页内，因果明确）

## 用户报告
「feiteliekaer_4 的三个符纸在已经通过动作贴上去的情况下，
  一些动作播放的是没有贴符纸的动画」

## 真源机制（已确认，见 TROUBLESHOOTING §667）
```
live2ddrag.lua:632-633  updateParameterUpdateFlag:
    if actionTrigger.type == DRAG_CLICK_ACTION(2) then _parameterUpdateFlag = true
live2d.lua:445-449      每帧:
    if getParameter() and getParameterUpdateFlag() and getParameterCom() then
        liveCom:ChangeParameterData(param, value)    ← 把参数重新写一遍
```
⇒ 符纸行的 type=2 ⇒ flag 恒真 ⇒ **每帧重写 Param162/163/164 ⇒ 覆盖 idle 曲线的 0**。
这就是「跨动作保留」的真源依据。

## 本探针要回答
我们的实现是否**对每个动作都生效**。做法：贴满三张 ⇒ 逐个播动作 ⇒ 每次读 core 真值。

## 判据
`Param162/163/164` 全部 >= 0.99 才算「保留成功」。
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


def _kill_stale():
    try:
        import subprocess
        cmd = ("Get-CimInstance Win32_Process -Filter \"Name='msedge.exe'\" | "
               "Where-Object { $_.CommandLine -match 'chrome_' } | "
               "ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }")
        return subprocess.run(['powershell', '-NoProfile', '-Command', cmd],
                              capture_output=True, text=True, timeout=30).returncode
    except Exception:
        return -1


def _rd(pg):
    try:
        st = pg.ev(READ)
        return json.loads(st) if isinstance(st, str) else {}
    except Exception:
        return {}


def _play(pg, g):
    try:
        pg.ev("(function(){try{window.__l2play(%s);}catch(e){}return 1})()" % json.dumps(g))
        return True
    except Exception:
        return False


def main():
    acts = sys.argv[1:] or ['main_2', 'main_3', 'main_1', 'idle1', 'idle2',
                            'touch_idle1', 'home', 'complete', 'login']
    _kill_stale()
    time.sleep(3)
    import cdp_helper
    pg = cdp_helper.open_page(
        'http://127.0.0.1:8777/gallery_v2/index.html?ship=%s' % MODEL,
        win=(1400, 900), tag='tleak2')
    try:
        time.sleep(13)
        for _ in range(30):
            if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
                break
            time.sleep(0.5)
        time.sleep(13)

        # ① 先切到能看见符纸的待机组
        print('=== ① 切到 idle21（符纸区在此组进画布）===')
        # 🔴 2026-12-13 实测：login 在播时普通 play('idle21') 会被 playing gate 拦下
        #    （_pg='login' 且 isPlayingNonIdle ⇒ return false）⇒ 组不变、符纸区不进画布。
        #    ⇒ 用 FORCE（play 第二参 = 3）绕过门控，并轮询确认真的切过去了。
        for attempt in range(8):
            try:
                pg.ev("(function(){try{window.__l2play('idle21', 3);}catch(e){}return 1})()")
            except Exception:
                pass
            time.sleep(2.0)
            d = _rd(pg)
            g = str(d.get('g') or '')
            print('  尝试 %d: 当前组=%s' % (attempt + 1, g))
            if g.startswith('idle'):
                break

        # ② 贴三张
        print()
        print('=== ② 连贴三张符纸 ===')
        for i in range(3):
            r = pg.ev(TAP)
            time.sleep(2.8)
            d = _rd(pg)
            print('  第 %d 次点 %-12s → %s' % (i + 1, r, {p: d.get(p) for p in PARAMS}))

        d0 = _rd(pg)
        base = {p: d0.get(p) for p in PARAMS}
        full = all((base.get(p) or 0) >= 0.99 for p in PARAMS)
        print()
        print('  贴满:', base, '✅' if full else '❌（没贴满，后面结论不可靠）')
        if not full:
            print('  ⚠️ 中止：三张没贴满')
            return 1

        # ③ 逐个动作
        print()
        print('=== ③ 逐个动作验证保留 ===')
        bad = []
        for a in acts:
            if not _play(pg, a):
                print('  %-14s ⚠️ 探针断连，中止' % a)
                break
            time.sleep(2.6)
            d = _rd(pg)
            cur = {p: d.get(p) for p in PARAMS}
            ok = all((cur.get(p) or 0) >= 0.99 for p in PARAMS)
            print('  %-14s g=%-10s %s cur=%s'
                  % (a, d.get('g'), '✅ 保留' if ok else '❌ 丢了', cur))
            if not ok:
                bad.append((a, d.get('g'), cur))

        print()
        print('=== 结论 ===')
        if bad:
            print('  以下动作把符纸参数写坏了（%d 个）:' % len(bad))
            for a, g, cur in bad:
                print('    %-14s g=%-10s %s' % (a, g, cur))
            return 1
        print('  全部动作都保留了符纸参数 ✅')
        return 0
    finally:
        try:
            cdp_helper.release_page(pg)
        except Exception:
            pass


if __name__ == '__main__':
    sys.exit(main())

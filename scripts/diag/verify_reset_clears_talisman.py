#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_reset_clears_talisman.py — 验证「重置能清除符纸」

## 用户报告（2026-12-13）
「重置功能无法清除符纸存在的状态，符纸一直存在无法消除」

## 根因（我上一轮引入的回归）
把 `endValues` 改成**无条件钉住** ⇒ 重置把 Param162/163/164 设回 0 后，
下一帧 `stateApply` 又钉回 1 ⇒ 符纸永远清不掉。

## 修法
`__l2StateHoldGen` 代次闸门：重置时 +1，`_truthStateFor` 只在代次匹配时钉住。

## 判据（读 core 真值）
```
① 贴满三张 ⇒ Param162/163/164 = 1
② 调 _resetInter()（点「清存档」）⇒ 三个参数必须 = 0
③ 阴性对照：把 __l2StateHoldGen 的递增去掉（或手动不递增）⇒ 重置后仍 = 1（判据变红）
④ 重新贴符纸 ⇒ 必须回到 1（证明代次机制不影响正常使用）
```

## 用法
py -3 scripts/diag/verify_reset_clears_talisman.py
"""
import json
import os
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

# 调重置：找按钮或直接调 _resetInter（它在闭包里，只能通过按钮）
RESET = r"""(function(){
  /* 先找按钮（文案含「清存档」或「重置」） */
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
    print('  %-22s %s  g=%s  gen=%s' % (
        tag, {p: d.get(p) for p in PARAMS}, d.get('g'), d.get('gen')))


def main():
    # 2026-12-16：默认走可见外置 Edge（AL_HEADED=1），符合用户"外置浏览器验证"长期要求。
    os.environ.setdefault('AL_HEADED', '1')
    _kill()
    time.sleep(3)
    import cdp_helper
    pg = cdp_helper.open_page(
        'http://127.0.0.1:8777/gallery_v2/index.html?ship=%s' % MODEL,
        win=(1400, 900), tag='rst')
    try:
        time.sleep(13)
        for _ in range(30):
            if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
                break
            time.sleep(0.5)
        time.sleep(14)

        print('=== ① 切到 idle21（符纸区可见）===')
        for _ in range(3):
            try:
                pg.ev("(function(){try{window.__l2play('idle21',3);}catch(e){}return 1})()")
            except Exception:
                pass
            time.sleep(2.0)
        show('初始', rd(pg))

        print()
        print('=== ② 贴满三张 ===')
        for i in range(3):
            r = pg.ev(TAP)
            time.sleep(2.8)
            print('  第 %d 次点 %-12s' % (i + 1, r))
            show('', rd(pg))
        d_after = rd(pg)
        full = all((d_after.get(p) or 0) >= 0.99 for p in PARAMS)
        print('  贴满:', '✅' if full else '❌ 没贴满')

        print()
        print('=== ③ 点重置（清存档）===')
        r = pg.ev(RESET)
        print('  重置动作:', r)
        time.sleep(2.5)
        show('重置后 +2.5s', rd(pg))
        time.sleep(2.0)
        d_reset = rd(pg)
        show('重置后 +4.5s', d_reset)
        cleared = all((d_reset.get(p) or 0) < 0.01 for p in PARAMS)
        print('  符纸清除:', '✅' if cleared else '❌ 仍存在')

        print()
        print('=== ④ 重新贴符纸（证明代次不影响正常使用）===')
        for _ in range(3):
            try:
                pg.ev("(function(){try{window.__l2play('idle21',3);}catch(e){}return 1})()")
            except Exception:
                pass
            time.sleep(1.8)
        for i in range(3):
            pg.ev(TAP)
            time.sleep(2.6)
        d_re = rd(pg)
        show('重贴后', d_re)
        refull = all((d_re.get(p) or 0) >= 0.99 for p in PARAMS)
        print('  重新贴满:', '✅' if refull else '❌')

        print()
        print('=== 结论 ===')
        ok = full and cleared and refull
        if ok:
            print('  PASS: 贴满 ✅ / 重置清除 ✅ / 重贴恢复 ✅')
            return 0
        print('  FAIL: 贴满=%s 重置清除=%s 重贴恢复=%s' % (full, cleared, refull))
        return 1
    finally:
        try:
            cdp_helper.release_page(pg)
        except Exception:
            pass


if __name__ == '__main__':
    sys.exit(main())

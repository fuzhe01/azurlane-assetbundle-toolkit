#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""probe_talisman_param_leak.py — 验证「贴符纸后播某些动作，符纸参数被写坏」

## 用户报告（2026-12-13）
「feiteliekaer_4 的三个符纸在已经通过动作贴上去的情况下，
  一些动作播放的是没有贴符纸的动画，参数保留出问题了」

## 要验证的
1. 贴满三张符纸 ⇒ Param162/163/164 应 = 1
2. 播一个「不该动符纸参数」的动作 ⇒ 三个参数应仍 = 1
3. 若被写成 0 ⇒ **找出是哪个动作写的**（这就是 param_diff 的写入者归属能力）

## 判据读载荷
直接读 `core.getParameterValueByIndex` 的真值。

## 用法
```
py -3 scripts/diag/probe_talisman_param_leak.py            # 默认扫一批动作
py -3 scripts/diag/probe_talisman_param_leak.py main_2 idle1 touch_idle1
```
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
        "o[p]=(v==null?null:+v.toFixed(4));});"
        "o.g=String((m.internalModel.motionManager.state||{}).currentGroup||'');"
        "return JSON.stringify(o);})()")

# 贴一张符纸：点当前可见的符纸区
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
               "Where-Object { $_.CommandLine -match 'azdiag' } | "
               "ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }")
        return subprocess.run(['powershell', '-NoProfile', '-Command', cmd],
                              capture_output=True, text=True, timeout=30).returncode
    except Exception:
        return -1


def main():
    acts = sys.argv[1:] or ['main_2', 'main_3', 'idle1', 'touch_idle1', 'login']
    _kill_stale()
    time.sleep(3)
    import cdp_helper
    pg = cdp_helper.open_page(
        'http://127.0.0.1:8777/gallery_v2/index.html?ship=%s' % MODEL,
        win=(1400, 900), tag='tleak')
    try:
        time.sleep(13)
        for _ in range(30):
            if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
                break
            time.sleep(0.5)
        time.sleep(13)

        print('=== ① 初始状态 ===')
        print(' ', pg.ev(READ))

        print()
        print('=== ② 连贴三张符纸 ===')
        for i in range(3):
            r = pg.ev(TAP)
            time.sleep(2.6)
            print('  第 %d 次点: %-12s → %s' % (i + 1, r, pg.ev(READ)))
        st_after = pg.ev(READ)
        print()
        print('  贴完:', st_after)

        try:
            d0 = json.loads(st_after)
        except Exception:
            d0 = {}
        base = {p: d0.get(p) for p in PARAMS}
        print('  基线:', base)
        if not all((base.get(p) or 0) >= 0.99 for p in PARAMS):
            print('  ⚠️ 三张没贴满，后面的结论不可靠')

        print()
        print('=== ③ 逐个播动作，看符纸参数是否被写坏 ===')
        bad = []
        for a in acts:
            try:
                pg.ev("(function(){try{window.__l2play(%s);}catch(e){}return 1})()" % json.dumps(a))
                time.sleep(2.2)
                st = pg.ev(READ)
            except Exception as e:
                print('  %-14s ⚠️ 探针断连（%s），跳过' % (a, type(e).__name__))
                break
            try:
                d = json.loads(st)
            except Exception:
                d = {}
            cur = {p: d.get(p) for p in PARAMS}
            ok = all((cur.get(p) or 0) >= 0.99 for p in PARAMS)
            flag = '✅ 保持' if ok else '❌ 被写坏'
            print('  %-14s %s  cur=%s' % (a, flag, cur))
            if not ok:
                bad.append((a, cur))
            # 回 idle 恢复，避免污染下一个动作
            try:
                pg.ev("(function(){try{window.__l2play('idle');}catch(e){}return 1})()")
                time.sleep(1.6)
            except Exception:
                break

        print()
        print('=== 结论 ===')
        if bad:
            print('  以下动作把符纸参数写坏了：')
            for a, cur in bad:
                print('    %-14s → %s' % (a, cur))
        else:
            print('  这批动作都没有写坏符纸参数（可能选的样本不对）')
        return 0
    finally:
        try:
            cdp_helper.release_page(pg)
        except Exception:
            pass


if __name__ == '__main__':
    sys.exit(main())

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_state_store_talisman.py — 方案②③容器化的符纸闭环判据（不依赖屏幕坐标）

## 为什么另写一份（2026-12-16）
旧 verify_reset_clears_talisman.py 靠屏幕坐标点 zone（__L2_LOCALHITALL +
l2wrap bounding rect），只在无头固定分辨率下能命中；可见外置 Edge 下返回
NO_ZONE。本判据改用**页面自己的出口** `window.__l2play(group)` 直接播 writer
动作 touch_drag8 —— 那正是"点符纸区"的效果（feiteliekaer_4 的 Param162/163/164
endValues 键就是 touch_drag7/8），既走产品真实 play 链，又不依赖坐标。

## 五步判据（核心是第③步"重置后播动作不复活"）
① 播 touch_drag8（贴符纸）        → 三参数 owner 授予、core=1
② _resetInter()（点清存档）        → 容器归位、owner 清空、core=0
③ 播 idle21（重置后播动作）        → core 仍 0（不复活）★ 旧 bug 就在这里复活
④ 再播 touch_drag8（重新贴）       → core=1（重新授予者正常）
⑤ 负面对照：reset 后手动 grant owner（模拟"漏清 owner"）→ 播 idle21 应复活=1
   —— 阴性必须复活，才证明①②的绿不是"恒绿"，判据有区分力（AGENTS 6.5）

## 用法
  AL_HEADED=1 py -3 scripts/diag/verify_state_store_talisman.py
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
        "var mir=(window.__l2StateOwners||{})['" + MODEL + "']||{};"
        "o.owners=Object.keys(mir).filter(function(k){return /^Param16[234]$/.test(k);});"
        "o.store=!!(window.__l2StateStoreRef&&window.__l2StateStoreRef());"
        "return JSON.stringify(o);})()")


def play(g):
    return ("(function(){try{window.__l2play('%s',3);return 'OK'}"
            "catch(e){return 'ERR:'+e.message}})()" % g)


RESET = ("(function(){try{if(typeof window.__l2ResetInter==='function'){window.__l2ResetInter();"
         "return 'OK'} var b=[].slice.call(document.querySelectorAll('button'))"
         ".find(function(x){return (x.textContent||'').indexOf('重置')>=0});"
         "if(b){b.click();return 'CLICK'} return 'NO_BTN'}catch(e){return 'ERR:'+e.message}})()")

GRANT = ("(function(){var st=window.__l2StateStoreRef&&window.__l2StateStoreRef();"
         "if(!st)return 'NO_STORE';"
         "st.grant('" + MODEL + "','Param162',1,'touch_drag8','negctrl');"
         "st.grant('" + MODEL + "','Param163',1,'touch_drag8','negctrl');"
         "st.grant('" + MODEL + "','Param164',1,'touch_drag8','negctrl');"
         "return 'OK'})()")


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
    print('  %-22s core=%s  owners=%s  g=%s  store=%s' % (
        tag, {p: d.get(p) for p in PARAMS}, d.get('owners'), d.get('g'), d.get('store')))


def main():
    os.environ.setdefault('AL_HEADED', '1')
    _kill()
    time.sleep(3)
    import cdp_helper
    pg = cdp_helper.open_page(
        'http://127.0.0.1:8777/gallery_v2/index.html?ship=%s' % MODEL,
        win=(1400, 900), tag='sstore')
    try:
        time.sleep(13)
        for _ in range(30):
            if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
                break
            time.sleep(0.5)
        time.sleep(12)

        print('=== ① 播 touch_drag8（贴符纸）===')
        print('  play:', pg.ev(play('touch_drag8')))
        time.sleep(4)
        d1 = rd(pg)
        show('贴符纸后', d1)
        full = all((d1.get(p) or 0) >= 0.99 for p in PARAMS)

        print()
        print('=== ② 重置（清存档）===')
        print('  reset:', pg.ev(RESET))
        time.sleep(4)
        d2 = rd(pg)
        show('重置后', d2)
        cleared = (all((d2.get(p) or 0) < 0.01 for p in PARAMS)
                   and not d2.get('owners'))

        print()
        print('=== ③ 重置后播 idle21（核心：不复活）===')
        print('  play:', pg.ev(play('idle21')))
        time.sleep(4)
        d3 = rd(pg)
        show('重置后播idle21', d3)
        no_revive = all((d3.get(p) or 0) < 0.01 for p in PARAMS)

        print()
        print('=== ④ 重新播 touch_drag8（重新贴）===')
        print('  play:', pg.ev(play('touch_drag8')))
        time.sleep(4)
        d4 = rd(pg)
        show('重贴后', d4)
        refull = all((d4.get(p) or 0) >= 0.99 for p in PARAMS)

        print()
        print('=== ⑤ 负面对照：reset 后手动 grant owner（模拟漏清）→ 播 idle21 应复活 ===')
        print('  reset:', pg.ev(RESET))
        time.sleep(3)
        print('  grant:', pg.ev(GRANT))
        print('  play:', pg.ev(play('idle21')))
        time.sleep(4)
        d5 = rd(pg)
        show('负面对照(owner未清)', d5)
        neg_revive = all((d5.get(p) or 0) >= 0.99 for p in PARAMS)

        print()
        print('=== 结论 ===')
        print('  贴满=%s 重置清除=%s 重置后不复活=%s 重贴恢复=%s 阴性复活(区分力)=%s' % (
            full, cleared, no_revive, refull, neg_revive))
        ok = full and cleared and no_revive and refull and neg_revive
        print('  PASS: 容器化闭环 + 负面对照有区分力' if ok else '  FAIL')
        return 0 if ok else 1
    finally:
        try:
            cdp_helper.release_page(pg)
        except Exception:
            pass


if __name__ == '__main__':
    sys.exit(main())

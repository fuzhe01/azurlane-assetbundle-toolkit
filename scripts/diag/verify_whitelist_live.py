"""通过**真实点击**触发 stateApply，验证 whitelist 接线（审核 S1 的实证）。

## 为什么 __l2play 不够
```
__l2play(name, 0) 直接调 motion，绕过了页面的 stateApply
⇒ _gateEnable 只在 stateApply 里被写（index.html L7759）
⇒ 必须走**点击判定区**这条真实路径
```

## 做法
从 __l2Hud.tap.areas 里找 onScreen 的区，取其屏幕坐标，用 CDP Input.dispatchMouseEvent 点击
"""
import json
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag')
sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

CUT = ('(function(){var tl=document.getElementById("mTabs");'
       'if(!tl)return "NO";for(var i=0;i<tl.children.length;i++){'
       'var c=tl.children[i];if(c.dataset&&c.dataset.k==="live2d"){'
       'c.click();return "OK";}}return "NOT_FOUND";})()')

MODEL = 'aerbien_3'

pg = cdp_helper.open_page(
    'http://127.0.0.1:8777/gallery_v2/index.html?ship=' + MODEL,
    win=(1400, 900), tag='wlclick')
try:
    time.sleep(18)
    print('切 tab:', pg.ev(CUT))
    for i in range(40):
        time.sleep(1)
        try:
            if pg.ev('typeof window.__l2play') == 'function' and \
               pg.ev('!!(window.__l2ModelRef && window.__l2ModelRef())') is True:
                break
        except Exception:
            pass

    print('\n=== 可点击区 ===')
    areas = pg.ev('window.__l2Hud && window.__l2Hud.tap ? window.__l2Hud.tap.areas : []')
    on_screen = [a for a in (areas or []) if a.get('onScreen')]
    print('  tap 总数 %d，onScreen %d' % (len(areas or []), len(on_screen)))
    for a in on_screen[:6]:
        print('    %-18s kind=%-8s circle=%-5s cx=%s cy=%s'
              % (a.get('draw'), a.get('kind'), a.get('circle'),
                 a.get('cx'), a.get('cy')))

    print('\n=== idle 态基线 ===')
    print('  gate:', pg.ev('(function(){try{var g=window.__l2GetGate();'
                           'if(!g||!g.enable)return "null";'
                           'return (typeof g.enable.size==="number")'
                           '?("Set "+g.enable.size):("Arr "+g.enable.length)}'
                           'catch(e){return "EXC"}})()'))
    print('  whitelist:', pg.ev('window.__l2Hud ? window.__l2Hud.machine.whitelist : -1'))

    # 用 CDP 发真实鼠标事件
    print('\n=== 点击一个 onScreen 区 ===')
    clicked = None
    for a in on_screen[:4]:
        cx, cy = a.get('cx'), a.get('cy')
        if not isinstance(cx, (int, float)) or not isinstance(cy, (int, float)):
            continue
        print('  点 (%s, %s) → %s' % (cx, cy, a.get('draw')))
        try:
            pg.send('Input.dispatchMouseEvent', {
                'type': 'mousePressed', 'x': int(cx), 'y': int(cy),
                'button': 'left', 'clickCount': 1})
            time.sleep(0.05)
            pg.send('Input.dispatchMouseEvent', {
                'type': 'mouseReleased', 'x': int(cx), 'y': int(cy),
                'button': 'left', 'clickCount': 1})
            clicked = a.get('draw')
        except Exception as e:
            print('    发送失败:', str(e)[:80])
            continue
        # 采样
        for k in range(10):
            time.sleep(0.2)
            g = pg.ev('(function(){try{var g=window.__l2GetGate();'
                      'if(!g||!g.enable)return null;'
                      'return (typeof g.enable.size==="number")'
                      '?Array.from(g.enable):g.enable}catch(e){return null}})()')
            wl = pg.ev('window.__l2Hud ? window.__l2Hud.machine.whitelist : -1')
            wli = pg.ev('window.__l2Hud ? window.__l2Hud.machine.wlIdle : ""')
            ab = pg.ev('window.__l2Hud ? JSON.stringify(window.__l2Hud.machine.able) : null')
            grp = pg.ev('window.__l2Hud ? window.__l2Hud.group : ""')
            if g or wl:
                print('    t+%.1fs group=%-14s whitelist=%-3s wlIdle=%r'
                      % (k * 0.2, grp, wl, wli))
                print('           gate=%s' % str(g)[:80])
                print('           able=%s' % ab)
                break
        else:
            print('    10 次采样内 whitelist 仍 0')
        if clicked:
            break
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass
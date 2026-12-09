"""验证 HUD 面板在真页面里能打开、有内容、可关闭（DoD 6.5）。"""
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
    win=(1400, 900), tag='panel')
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

    print()
    print('=== ① 入口是否就绪 ===')
    for name, expr in [
        ('L2DHudPanel', 'typeof window.L2DHudPanel'),
        ('__l2HudPanelToggle', 'typeof window.__l2HudPanelToggle'),
        ('__l2HudCollect', 'typeof window.__l2HudCollect'),
        ('默认未打开', 'window.__l2HudPanelOpen === undefined'),
    ]:
        print('  %-22s %r' % (name, pg.ev(expr)))

    print()
    print('=== ② 打开面板 ===')
    print('  toggle(true):', pg.ev('window.__l2HudPanelToggle(true)'))
    time.sleep(0.6)
    print('  __l2HudPanelOpen:', pg.ev('window.__l2HudPanelOpen'))
    print('  DOM 存在:', pg.ev('!!document.getElementById("l2hud-panel")'))
    print('  可见:', pg.ev('(function(){var e=document.getElementById("l2hud-panel");'
                          'return e ? !e.hidden : null})()'))
    print('  样式注入:', pg.ev('!!document.getElementById("l2hud-style")'))

    print()
    print('=== ③ 面板内容（真读 DOM 文本）===')
    r = pg.ev('(function(){'
              'var e=document.getElementById("l2hud-panel");'
              'if(!e) return "no-dom";'
              'var t=e.textContent||"";'
              'return JSON.stringify({'
              'len:t.length,'
              'head:(e.querySelector(".l2hud-head")||{}).textContent||"",'
              'secs:e.querySelectorAll(".l2hud-sec").length,'
              'summaryTitles:Array.prototype.map.call('
              '  e.querySelectorAll(".l2hud-sec > summary"),'
              '  function(s){return s.textContent.slice(0,14)}),'
              'kvCount:e.querySelectorAll(".l2hud-kv").length,'
              'bars:e.querySelectorAll(".l2hud-bar").length,'
              'sample:t.slice(0,300)'
              '});})()')
    print(' ', r)
    d = json.loads(r) if r and r.startswith('{') else {}

    print()
    print('=== ④ 判据 ===')
    checks = [
        ('DOM 存在', pg.ev('!!document.getElementById("l2hud-panel")') is True),
        ('可见', pg.ev('(function(){var e=document.getElementById("l2hud-panel");'
                       'return e ? !e.hidden : false})()') is True),
        ('样式注入', pg.ev('!!document.getElementById("l2hud-style")') is True),
        ('有头部文本', bool(d.get('head'))),
        ('section >= 6', (d.get('secs') or 0) >= 6),
        ('kv >= 10', (d.get('kvCount') or 0) >= 10),
        ('文本长度 > 100', (d.get('len') or 0) > 100),
    ]
    allok = True
    for n, v in checks:
        allok = allok and v
        print('  %-20s %s' % (n, '✅' if v else '❌'))
    print()
    print('  头部:', d.get('head'))
    print('  section 数:', d.get('secs'))
    print('  标题:', d.get('summaryTitles'))
    print('  kv 数:', d.get('kvCount'), ' 刻度条:', d.get('bars'))

    print()
    print('=== ⑤ 关闭面板 ===')
    pg.ev('window.__l2HudPanelToggle(false)')
    time.sleep(0.4)
    closed = pg.ev('(function(){var e=document.getElementById("l2hud-panel");'
                   'return e ? e.hidden : null})()')
    print('  hidden:', closed)
    checks2 = [('关闭后 hidden=true', closed is True)]
    for n, v in checks2:
        allok = allok and v
        print('  %-20s %s' % (n, '✅' if v else '❌'))

    # 再开一次，验证可重复
    pg.ev('window.__l2HudPanelToggle(true)')
    time.sleep(0.4)
    print('  再开:', pg.ev('window.__l2HudPanelOpen'))

    print()
    print('总判定:', 'PASS' if allok else 'FAIL')
    if not allok:
        raise SystemExit(1)
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass
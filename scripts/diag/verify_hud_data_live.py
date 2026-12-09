"""修正版 HUD 端到端验证：用简单表达式逐项取值，不塞大函数。"""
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

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=aerbien_3',
                          win=(1400, 900), tag='hudv2')
try:
    time.sleep(18)
    print('切 tab:', pg.ev(CUT))

    # 等就绪
    for i in range(40):
        time.sleep(1)
        try:
            if pg.ev('typeof window.__l2play') == 'function' and \
               pg.ev('!!(window.__l2ModelRef && window.__l2ModelRef())') is True:
                print('就绪 t+%ds' % i)
                break
        except Exception:
            pass

    # 等 HUD 自动 install（我的代码在 renderLive2D 末尾做了）
    for i in range(20):
        t = pg.ev('typeof window.__l2HudCollect')
        if t == 'function':
            print('HUD 自动 install 成功 t+%ds' % i)
            break
        time.sleep(0.5)
    else:
        print('HUD 未自动 install，手动装')
        pg.ev('(function(){try{window.L2DHudData.install()}catch(e){}return 1})()')

    print('\n=== 逐项读数（简单表达式）===')
    items = [
        ('__l2HudCollect', 'typeof window.__l2HudCollect'),
        ('L2DHudData', 'typeof window.L2DHudData'),
        ('__l2Now', 'typeof window.__l2Now'),
        ('__l2SkinKey', 'typeof window.__l2SkinKey'),
        ('__l2RowsOf', 'typeof window.__l2RowsOf'),
        ('__l2Hud.t', 'window.__l2Hud ? window.__l2Hud.t : null'),
        ('__l2Hud.skinKey', 'window.__l2Hud ? window.__l2Hud.skinKey : null'),
        ('__l2Hud.group', 'window.__l2Hud ? window.__l2Hud.group : null'),
        ('__l2Hud.machine.idle', 'window.__l2Hud && window.__l2Hud.machine ? window.__l2Hud.machine.idle : null'),
        ('__l2Hud.machine.machines.length',
         'window.__l2Hud && window.__l2Hud.machine && window.__l2Hud.machine.machines ? window.__l2Hud.machine.machines.length : -1'),
        ('__l2Hud.state.total', 'window.__l2Hud && window.__l2Hud.state ? window.__l2Hud.state.total : -1'),
        ('__l2Hud.state.litCount', 'window.__l2Hud && window.__l2Hud.state ? window.__l2Hud.state.litCount : -1'),
        ('__l2Hud.tap.count', 'window.__l2Hud && window.__l2Hud.tap ? window.__l2Hud.tap.count : -1'),
        ('__l2Hud.motion.clips.length',
         'window.__l2Hud && window.__l2Hud.motion && window.__l2Hud.motion.clips ? window.__l2Hud.motion.clips.length : -1'),
        ('__l2Hud.diff.count', 'window.__l2Hud && window.__l2Hud.diff ? window.__l2Hud.diff.count : -1'),
        ('__l2Hud.view.zoom', 'window.__l2Hud && window.__l2Hud.view ? window.__l2Hud.view.zoom : null'),
        ('keys', 'window.__l2Hud ? Object.keys(window.__l2Hud).sort().join(",") : ""'),
        ('rowsOf 返回条数', '(function(){try{var r=window.__l2RowsOf(window.__l2Hud?window.__l2Hud.skinKey:"");return r?r.length:-1}catch(e){return -2}})()'),
    ]
    got = {}
    for name, expr in items:
        try:
            v = pg.ev(expr)
            got[name] = v
            print('  %-38s %r' % (name, v))
        except Exception as e:
            print('  %-38s EXC %s' % (name, str(e)[:60]))

    # 时源钉住
    print('\n=== 时源钉住 ===')
    try:
        print('  钉住前 t =', pg.ev('window.__l2HudCollect ? window.__l2HudCollect().t : null'))
        pg.ev('window.__l2ClockOverride = { seconds: 123 };')
        t1 = pg.ev('window.__l2HudCollect().t')
        pg.ev('window.__l2ClockOverride = { seconds: 456 };')
        t2 = pg.ev('window.__l2HudCollect().t')
        pg.ev('delete window.__l2ClockOverride;')
        print('  钉住 123 ->', t1)
        print('  钉住 456 ->', t2)
        pin_ok = (abs(t1 - 123) < 0.01 and abs(t2 - 456) < 0.01)
        print('  钉住生效:', pin_ok)
    except Exception as e:
        print('  EXC:', str(e)[:100])
        pin_ok = False

    print('\n' + '=' * 70)
    print('判据')
    print('=' * 70)
    checks = [
        ('__l2HudCollect 可调用', got.get('__l2HudCollect') == 'function'),
        ('L2DHudData 已加载', got.get('L2DHudData') == 'object'),
        ('__l2Now 存在', got.get('__l2Now') == 'function'),
        ('__l2RowsOf 存在', got.get('__l2RowsOf') == 'function'),
        ('__l2Hud.skinKey 非空', bool(got.get('__l2Hud.skinKey'))),
        ('machine.idle 非 null', got.get('__l2Hud.machine.idle') is not None),
        ('machine.machines > 0', (got.get('__l2Hud.machine.machines.length') or -1) > 0),
        ('state.total > 0', (got.get('__l2Hud.state.total') or -1) > 0),
        ('state.litCount > 0', (got.get('__l2Hud.state.litCount') or -1) > 0),
        ('tap.count > 0', (got.get('__l2Hud.tap.count') or -1) > 0),
        ('motion.clips > 0', (got.get('__l2Hud.motion.clips.length') or -1) > 0),
        ('rowsOf 有数据', (got.get('rowsOf 返回条数') or -1) > 0),
        ('阴性: 钉住时间生效', pin_ok),
    ]
    allok = True
    for n, v in checks:
        allok = allok and v
        print('  %-30s %s' % (n, '✅' if v else '❌'))
    print()
    print('总判定:', 'PASS' if allok else 'FAIL')
    sys.exit(0 if allok else 1)
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass
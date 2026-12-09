"""验证 l2d_game_constants 在页面里真的可用（DoD 6.5：真调用 + 贴返回值）。"""
import json
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag')
sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

pg = cdp_helper.open_page(
    'http://127.0.0.1:8777/gallery_v2/index.html?ship=aerbien_3',
    win=(1400, 900), tag='constchk')
try:
    time.sleep(18)
    print('=== ① 全局是否挂上 ===')
    print('  typeof window.L2DGameConst:', pg.ev('typeof window.L2DGameConst'))

    print()
    print('=== ② 常量真值（逐个读，S1-S8）===')
    keys = ['LIVE2D_UI_WIDTH', 'LIVE2D_ROOT_SCALE', 'MELLOW_FALLBACK_SHIFT_X',
            'MELLOW_FALLBACK_SHIFT_Y', 'HALF_BODY_OFFSET_Y', 'DRAG_REF_WIDTH',
            'CLICK_RADIUS', 'CLICK_TIME', 'CLICK_CONFIRM', 'VALUE_EPS',
            'SMOOTH_RATE', 'RELATION_EPS']
    for k in keys:
        v = pg.ev('(window.L2DGameConst && window.L2DGameConst.%s !== undefined)'
                  ' ? JSON.stringify(window.L2DGameConst.%s) : "undefined"' % (k, k))
        print('  %-24s %s' % (k, v))

    print()
    print('=== ③ HALF_BODY_PAINTINGS（S4，6 个名字）===')
    print(' ', pg.ev('window.L2DGameConst && window.L2DGameConst.HALF_BODY_PAINTINGS'
                     ' ? JSON.stringify(window.L2DGameConst.HALF_BODY_PAINTINGS) : "undefined"'))

    print()
    print('=== ④ 函数可用性（computeFraming / stepSmooth）===')
    print('  computeFraming:', pg.ev('typeof (window.L2DGameConst||{}).computeFraming'))
    print('  stepSmooth    :', pg.ev('typeof (window.L2DGameConst||{}).stepSmooth'))

    print()
    print('=== ⑤ 真调一次 computeFraming（贴返回值）===')
    r = pg.ev('(function(){try{'
              'var F=window.L2DGameConst;'
              'if(!F||typeof F.computeFraming!=="function") return "no-fn";'
              'var a=F.computeFraming({viewW:1400, viewH:900, ppu:1, rootScale:52,'
              '  modelW:2048, modelH:2048, l2dShift:[0,0]});'
              'var b=F.computeFraming({viewW:1400, viewH:900, ppu:1, rootScale:52,'
              '  modelW:2048, modelH:2048, l2dShift:[145,10]});'
              'return JSON.stringify({zero:a, shifted:b});'
              '}catch(e){return "EXC "+String(e).slice(0,100)}})()')
    print(' ', r)

    print()
    print('=== ⑥ 阴性：改 l2dShift 后结果必须变 ===')
    d = json.loads(r) if r and r.startswith('{') else {}
    a, b = d.get('zero') or {}, d.get('shifted') or {}
    if a and b:
        changed = (a.get('x') != b.get('x')) or (a.get('y') != b.get('y'))
        print('  zero   : %s' % json.dumps(a)[:110])
        print('  shifted: %s' % json.dumps(b)[:110])
        print('  x/y 有变化:', changed)
    else:
        print('  ⚠️ computeFraming 返回不符合预期')
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass
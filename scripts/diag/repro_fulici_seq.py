"""完全复刻回归流程，诊断 fulici_2/TouchDrag2 为何在回归中失败而手动成功。"""
import json
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag')
sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

CUT = ('(function(){var tl=document.getElementById("mTabs");'
       'for(var i=0;i<tl.children.length;i++){var c=tl.children[i];'
       'if(c.dataset&&c.dataset.k==="live2d"){'
       'if(!c.classList.contains("on"))c.click();return "OK";}}return "NO";})()')

PROBE = ('(function(){var f=window.__L2_SCREENOF;if(typeof f!=="function")return false;'
         'var ns=["TouchDrag23","TouchDrag25","TouchDrag1","TouchHead","TouchBody","TouchSpecial"];'
         'for(var i=0;i<ns.length;i++){try{var s=f(ns[i]);if(s&&s.cx!==undefined)return true;}'
         'catch(e){}}return false;})()')

GROUP = ('(function(){var m=window.__l2ModelRef();'
         'return m?String(m.internalModel.motionManager.state.currentGroup||""):""})()')

NAMES = ['TouchDrag1', 'TouchDrag2']
NAMES_J = json.dumps(NAMES)

STABLE = ('(function(names){var f=window.__L2_SCREENOF;var a={},b={};'
          'for(var i=0;i<names.length;i++){var n=names[i],s=null;try{s=f(n);}catch(e){}'
          'a[n]=s&&s.cx!==undefined?[s.cx,s.cy]:null;}'
          'for(var j=0;j<names.length;j++){var m=names[j],t=null;try{t=f(m);}catch(e){}'
          'b[m]=t&&t.cx!==undefined?[t.cx,t.cy]:null;}'
          'var same=0,nn=0;for(var k in a){if(a[k]&&b[k]){nn++;'
          'if(a[k][0]===b[k][0]&&a[k][1]===b[k][1])same++;}}'
          'return JSON.stringify({ok:(nn>0&&same===nn)});})(%s)' % NAMES_J)

LOC = ('(function(names){var o={};var f=window.__L2_SCREENOF;'
       'for(var i=0;i<names.length;i++){var n=names[i];var s=f(n);'
       'if(s&&s.cx!==undefined){var hit=window.__L2_LOCALHIT?window.__L2_LOCALHIT(s.cx,s.cy):null;'
       'o[n]={sx:s.cx,sy:s.cy,n:s.n,box:s.box,hit:hit};}else{o[n]=null;}}'
       'return JSON.stringify(o);})(%s)' % NAMES_J)

VAL = ('(function(){var m=window.__l2ModelRef(),cm=m.internalModel.coreModel;var o={};'
       '["touch_drag1","touch_drag2"].forEach(function(p){var i=cm.getParameterIndex(p);'
       'o[p]=i>=0?+cm.getParameterValueByIndex(i).toFixed(2):null;});return JSON.stringify(o);})()')

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=fulici_2',
                          win=(1400, 900), tag='fulrepl')
try:
    time.sleep(10)
    print('CUT:', pg.ev(CUT))
    time.sleep(12)
    for _ in range(80):
        if pg.ev(PROBE) is True:
            break
        time.sleep(0.5)
    pg.ev("(function(){try{window.__l2play('idle1')}catch(e){};return 1})()")
    time.sleep(2.5)

    cur = ''
    for _ in range(3):
        cur = pg.ev(GROUP)
        if cur == 'idle1':
            break
        pg.ev("(function(){try{window.__l2play('idle1')}catch(e){};return 1})()")
        time.sleep(1.5)
    print('group:', cur)

    streak = 0
    for _ in range(24):
        r = pg.ev(STABLE)
        if isinstance(r, str):
            try:
                r = json.loads(r)
            except Exception:
                r = {}
        ok = r.get('ok')
        streak = streak + 1 if ok else 0
        if streak >= 3:
            break
        time.sleep(0.5)
    print('stable streak:', streak)
    print('值:', pg.ev(VAL))

    loc = pg.ev(LOC)
    if isinstance(loc, str):
        loc = json.loads(loc)
    print('loc:', json.dumps(loc, ensure_ascii=False))

    L = loc.get('TouchDrag2')
    if not L:
        print('TouchDrag2 无几何')
    else:
        sx, sy = L['sx'], L['sy']
        print('D2 at (%s,%s) n=%s box=%s hit=%s'
              % (sx, sy, L.get('n'), L.get('box'), L.get('hit')))
        h = pg.ev('(function(){return window.__L2_LOCALHIT?window.__L2_LOCALHIT(%d,%d):null})()'
                  % (sx, sy))
        print('二次命中:', h)
        pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseMoved', 'x': sx, 'y': sy})
        pg.cmd('Input.dispatchMouseEvent', {'type': 'mousePressed', 'x': sx, 'y': sy,
                                            'button': 'left', 'clickCount': 1})
        time.sleep(0.08)
        pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseReleased', 'x': sx, 'y': sy,
                                            'button': 'left', 'clickCount': 1})
        time.sleep(1.5)
        print('点后值:', pg.ev(VAL))
        print('clickRule:', pg.ev('(function(){return JSON.stringify(window.__l2ClickRule||null);})()'))
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass
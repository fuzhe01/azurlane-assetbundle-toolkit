"""用运行时探针确认 `_type1Judge` 是否真的未定义，以及哪一段被 catch 吞了。

## 手段
① 在页面里 `eval('typeof _type1Judge')` —— 直接问作用域
② hook window.onerror / L2 的错误记录出口
③ 触发用户报的路径：点 TouchDrag2/3（buleisite_2）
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

PLAY = "(function(){try{window.__l2play('idle1')}catch(e){};return 1})()"
READY = ('(function(){return typeof window.__l2play==="function" '
         '&& !!(window.__l2ModelRef&&window.__l2ModelRef())})()')
GROUP = ('(function(){try{var m=window.__l2ModelRef();'
         'return m?String(m.internalModel.motionManager.state.currentGroup||""):""}'
         'catch(e){return ""}})()')

# ① 装错误捕获（在任何点击之前）
HOOK = r"""(function(){
  window.__tjErrs = [];
  if(!window.__tjHooked){
    window.__tjHooked = 1;
    var _orig = window.__l2ErrRec;
    window.__l2ErrRec = function(name, e){
      try{ window.__tjErrs.push({n:String(name), m:String(e&&e.message||e).slice(0,160)}); }catch(x){}
      if(typeof _orig === 'function'){ try{ return _orig(name, e); }catch(x){} }
    };
    window.addEventListener('error', function(ev){
      try{ window.__tjErrs.push({n:'window.onerror', m:String(ev.message).slice(0,160)}); }catch(x){}
    });
  }
  return JSON.stringify({hooked:true, already:window.__tjErrs.length});
})()"""

# ② 探 scope（页面脚本是 IIFE，外部 eval 看不到局部变量；
#    改为检查"有没有留下判据痕迹"）
PROBE = r"""(function(){
  var o={};
  o.typeJudgeErr = window.__l2TypeJudgeErr || null;
  o.apiMissing = window.__l2TypeJudgeApiMissing || null;
  o.errs = (window.__tjErrs || []).slice(-8);
  /* 触发路径的关键出口是否存在 */
  o.hasActionFor = typeof window.__l2ActionFor === 'function';
  o.hasZoneStateFor = typeof window.__l2ZoneStateFor === 'function';
  o.hasTypeJudgeGlobal = !!(window.L2DTypeJudge && window.L2DTypeJudge.createTypeJudge);
  return JSON.stringify(o);
})()"""

SCREENOF = ('(function(n){var s=window.__L2_SCREENOF?window.__L2_SCREENOF(n):null;'
            'if(!s||s.cx===undefined)return JSON.stringify({err:"NO_GEOM"});'
            'var h=window.__L2_LOCALHIT?window.__L2_LOCALHIT(s.cx,s.cy):null;'
            'return JSON.stringify({at:[s.cx,s.cy],n:s.n,hit:h});})')

PILL = '(function(){var p=document.getElementById("l2Hit");return p?p.textContent:"NO_PILL"})()'


def main():
    pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=buleisite_2',
                              win=(1400, 900), tag='tjprobe')
    try:
        time.sleep(22)
        print('切 tab:', pg.ev(CUT))
        # 等就绪
        for _ in range(40):
            try:
                if pg.ev(READY) is True:
                    break
            except Exception:
                pass
            time.sleep(0.75)
        # 装错误钩子（点击之前）
        print('装钩子:', pg.ev(HOOK))
        # 进 idle1
        pg.ev(PLAY)
        g = ''
        for _ in range(16):
            time.sleep(0.5)
            g = pg.ev(GROUP)
            if g == 'idle1':
                break
        print('group:', g)

        print('\n=== 基线 ===')
        print(' ', pg.ev(PROBE))

        # 点 TouchDrag2 / TouchDrag3（用户报的区）
        for z in ('TouchDrag2', 'TouchDrag3'):
            geo = pg.ev(SCREENOF + '(' + json.dumps(z) + ')')
            print('\n--- %s: %s' % (z, geo))
            try:
                gd = json.loads(geo) if isinstance(geo, str) else geo
            except Exception:
                gd = {}
            if gd.get('err') or gd.get('hit') != z:
                print('   几何不可用，跳过')
                continue
            sx, sy = gd['at']
            pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseMoved', 'x': sx, 'y': sy})
            pg.cmd('Input.dispatchMouseEvent', {'type': 'mousePressed', 'x': sx, 'y': sy,
                                                'button': 'left', 'clickCount': 1})
            time.sleep(0.08)
            pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseReleased', 'x': sx, 'y': sy,
                                                'button': 'left', 'clickCount': 1})
            time.sleep(1.2)
            print('   点后 pill:', pg.ev(PILL))
            print('   错误记录:', pg.ev(PROBE))
    finally:
        try:
            cdp_helper.release_page(pg)
        except Exception:
            pass


main()
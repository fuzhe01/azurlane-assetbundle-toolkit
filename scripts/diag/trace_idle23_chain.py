"""追踪 TouchIdle23 点击的完整调用链：onDown → onUp → fireTrigger 各步状态。

## 已排除
- ACTION_MAP 有 TouchIdle23（action=idle, fallback_idle=23, ignore_action=1）
- ignore_action 门控：当前 group=idle，isPlayingNonIdle('idle')=false ⇒ 不拦

## 要查
① 点击是否真的进了 onDown/onUp
② localHit 是否命中 TouchIdle23
③ fireTrigger 是否被调用、结果如何
"""
import json
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag')
sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

CUT = r"""(function(){var tl=document.getElementById('mTabs');if(!tl)return 'NO';
for(var i=0;i<tl.children.length;i++){var c=tl.children[i];
if(c.dataset&&c.dataset.k==='live2d'&&!c.classList.contains('dis')){
if(c.classList.contains('on'))return 'A';c.click();return 'OK';}}return 'NO_TAB';})()"""

# 装 hook：记录 fireTrigger 调用 + localHit 结果
HOOK = r"""(function(){
  if(window.__idle23Hook) return 'ALREADY';
  window.__idle23Hook=1;
  window.__idle23Log=[];
  /* 1. hook play() 看有没有被调用 */
  var origPlay=window.__l2play;
  if(typeof origPlay==='function'){
    window.__l2play=function(g){
      window.__idle23Log.push({t:'play', g:String(g)});
      return origPlay.apply(this,arguments);
    };
  }
  /* 2. 暴露 localHit 结果（点击时页面内部会调） */
  var origLH=window.__l2LocalHitAll;
  if(typeof origLH==='function'){
    window.__l2LocalHitAll=function(x,y){
      var r=origLH(x,y);
      if(window.__idle23Log.length<80){
        var names=(r||[]).map(function(o){return o&&o.name;}).filter(Boolean);
        window.__idle23Log.push({t:'hit', at:[Math.round(x),Math.round(y)], names:names});
      }
      return r;
    };
  }
  return 'HOOKED';})()"""

READ = r"""(function(){
  return JSON.stringify({log:(window.__idle23Log||[]).slice(-20),
    gate:window.__l2GateDbg||null, cd:window.__l2CdDbg||null,
    armed:window.__l2ArmedBlocked||0,
    missing:window.__l2MissingGroup||[]});})()"""

LOCATE = r"""(function(){
  var cv=document.querySelector('#l2wrap canvas');
  if(!cv) return '{}';
  var cr=cv.getBoundingClientRect(), W=cv.width, H=cv.height;
  var f=window.__L2_HIT;
  for(var iy=0;iy<=200;iy++) for(var ix=0;ix<=300;ix++){
    var lx=W*ix/300, ly=H*iy/200;
    var h=null; try{ h=f(lx,ly); }catch(e){ continue; }
    if(!h) continue;
    var nm=(typeof h==='string')?h:(h.name||h.id);
    if(nm==='TouchIdle23'){
      return JSON.stringify({sx:Math.round(cr.left+lx/W*cr.width),
                             sy:Math.round(cr.top+ly/H*cr.height)});
    }
  }
  return '{}';})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='trace23')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(9)
    print('装 hook:', pg.ev(HOOK))
    pt = pg.ev(LOCATE)
    print('坐标:', pt)
    if isinstance(pt, str):
        try:
            pt = json.loads(pt)
        except Exception:
            pt = {}
    if pt.get('sx'):
        sx, sy = pt['sx'], pt['sy']
        print(f'真实点击 ({sx},{sy})')
        pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseMoved', 'x': sx, 'y': sy})
        pg.cmd('Input.dispatchMouseEvent', {'type': 'mousePressed', 'x': sx, 'y': sy,
                                            'button': 'left', 'clickCount': 1})
        time.sleep(0.08)
        pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseReleased', 'x': sx, 'y': sy,
                                            'button': 'left', 'clickCount': 1})
        time.sleep(2)
        r = pg.ev(READ)
        if isinstance(r, str):
            try:
                r = json.loads(r)
            except Exception:
                r = {}
        print('\n调用链:')
        for it in (r.get('log') or []):
            print('  ', json.dumps(it, ensure_ascii=False))
        print('\ngate:', r.get('gate'), ' cd:', r.get('cd'), ' armed:', r.get('armed'))
        print('missing groups:', r.get('missing'))
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass
"""用 TouchIdle23 的真实坐标做点击实验，验证 TouchIdle23「有时无效」问题。

## 已定位
`__L2_HIT(26, 981)` 命中 TouchIdle23（画布本地坐标，画布 2098x1366）
换算屏幕：screenX = canvasLeft + 26/2098*canvasWidth

## 用户报
「点击 idle21 动作中的判定区 TouchIdle23 有时无效果，有时错误地播放了默认 idle」
「idle12 动作中的 touchidle13 也是类似的问题」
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

LOCATE = r"""(function(){
  var cv=document.querySelector('#l2wrap canvas');
  if(!cv) return JSON.stringify({err:'NO_CANVAS'});
  var cr=cv.getBoundingClientRect();
  var W=cv.width, H=cv.height;
  var f=window.__L2_HIT;
  var want=['TouchIdle23','TouchIdle13','TouchDrag6','TouchDrag7','TouchDrag8'];
  var found={};
  /* 细扫（判定区很小，用 300x200） */
  for(var iy=0;iy<=200;iy++){
    for(var ix=0;ix<=300;ix++){
      var lx=W*ix/300, ly=H*iy/200;
      var h=null; try{ h=f(lx,ly); }catch(e){ continue; }
      if(!h) continue;
      var nm=(typeof h==='string')?h:(h.name||h.id);
      if(!nm||want.indexOf(nm)<0) continue;
      if(!found[nm]) found[nm]={n:0,minx:1e9,maxx:-1e9,miny:1e9,maxy:-1e9};
      var v=found[nm]; v.n++;
      if(lx<v.minx)v.minx=lx; if(lx>v.maxx)v.maxx=lx;
      if(ly<v.miny)v.miny=ly; if(ly>v.maxy)v.maxy=ly;
    }
  }
  var out={canvas:{rect:[+cr.left.toFixed(0),+cr.top.toFixed(0),+cr.width.toFixed(0),+cr.height.toFixed(0)],
                   wh:[W,H]}, zones:{}};
  Object.keys(found).forEach(function(k){
    var v=found[k];
    var lx=(v.minx+v.maxx)/2, ly=(v.miny+v.maxy)/2;
    out.zones[k]={n:v.n,
      local:[Math.round(lx),Math.round(ly)],
      screen:[Math.round(cr.left+lx/W*cr.width), Math.round(cr.top+ly/H*cr.height)],
      box:[Math.round(v.minx),Math.round(v.miny),Math.round(v.maxx),Math.round(v.maxy)]};
  });
  return JSON.stringify(out);})()"""

STATE = r"""(function(){
  var m=window.__l2ModelRef&&window.__l2ModelRef();
  var mm=m&&m.internalModel&&m.internalModel.motionManager;
  var cm=m&&m.internalModel&&m.internalModel.coreModel;
  var g=function(n){try{var i=cm.getParameterIndex(n);return i>=0?+cm.getParameterValueByIndex(i).toFixed(2):null;}catch(e){return null;}};
  return JSON.stringify({group:mm?mm.state.currentGroup:null,
    d29:g('touch_drag29'),d30:g('touch_drag30')});})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='idle23')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(9)
    r = pg.ev(LOCATE)
    if isinstance(r, str):
        try:
            r = json.loads(r)
        except Exception:
            r = {}
    print('定位结果:', json.dumps(r, ensure_ascii=False, indent=1))

    z = (r.get('zones') or {})
    if 'TouchIdle23' in z:
        sx, sy = z['TouchIdle23']['screen']
        print(f"\n=== 真实点击 TouchIdle23 @ ({sx},{sy}) ===")
        print('点前:', pg.ev(STATE))
        pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseMoved', 'x': sx, 'y': sy})
        pg.cmd('Input.dispatchMouseEvent', {'type': 'mousePressed', 'x': sx, 'y': sy,
                                            'button': 'left', 'clickCount': 1})
        time.sleep(0.1)
        pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseReleased', 'x': sx, 'y': sy,
                                            'button': 'left', 'clickCount': 1})
        time.sleep(2)
        print('点后:', pg.ev(STATE))
        time.sleep(3)
        print('t+5s:', pg.ev(STATE))
    else:
        print('\nTouchIdle23 未定位到')
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass
"""在 idle21 播放中定位 touch_drag6/7/8 并真实点击，验证符纸行为。

## 关键
判定区随动画移动 ⇒ 必须先播 idle21（符纸场景），再定位点击。
用 `__l2play('idle21')` 播（idle21 是待机组，能播）。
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

# 扫全画布找目标区（本地坐标）
LOCATE = r"""(function(want){
  var cv=document.querySelector('#l2wrap canvas');
  if(!cv) return JSON.stringify({err:'NO_CANVAS'});
  var cr=cv.getBoundingClientRect(), W=cv.width, H=cv.height;
  var f=window.__L2_HIT;
  var found={};
  for(var iy=0;iy<=240;iy++){
    for(var ix=0;ix<=360;ix++){
      var lx=W*ix/360, ly=H*iy/240;
      var h=null; try{ h=f(lx,ly); }catch(e){ continue; }
      if(!h) continue;
      var nm=(typeof h==='string')?h:(h.name||h.id);
      if(!nm || want.indexOf(nm)<0) continue;
      if(!found[nm]) found[nm]={n:0,minx:1e9,maxx:-1e9,miny:1e9,maxy:-1e9};
      var v=found[nm]; v.n++;
      if(lx<v.minx)v.minx=lx; if(lx>v.maxx)v.maxx=lx;
      if(ly<v.miny)v.miny=ly; if(ly>v.maxy)v.maxy=ly;
    }
  }
  var out={};
  Object.keys(found).forEach(function(k){
    var v=found[k];
    var lx=(v.minx+v.maxx)/2, ly=(v.miny+v.maxy)/2;
    out[k]={n:v.n,
      screen:[Math.round(cr.left+lx/W*cr.width), Math.round(cr.top+ly/H*cr.height)],
      local:[Math.round(lx),Math.round(ly)]};
  });
  return JSON.stringify(out);
})(__WANT__)"""

STATE = r"""(function(){
  var m=window.__l2ModelRef&&window.__l2ModelRef();
  var mm=m&&m.internalModel&&m.internalModel.motionManager;
  var cm=m&&m.internalModel&&m.internalModel.coreModel;
  var g=function(n){try{var i=cm.getParameterIndex(n);return i>=0?+cm.getParameterValueByIndex(i).toFixed(2):null;}catch(e){return null;}};
  return JSON.stringify({group:mm?mm.state.currentGroup:null,
    p162:g('Param162'),p163:g('Param163'),p164:g('Param164')});})()"""

PLAY = r"""(function(g){try{window.__l2play(g);return 'OK';}catch(e){return 'ERR:'+e}})()"""

WANT = '["TouchDrag6","TouchDrag7","TouchDrag8","TouchIdle23"]'

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='idle21exp')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(9)

    print('播 idle21:', pg.ev(PLAY.replace('__G__', 'idle21')))
    time.sleep(3)
    print('状态:', pg.ev(STATE))

    print('\n=== idle21 播放中定位判定区 ===')
    r = pg.ev(LOCATE.replace('__WANT__', WANT))
    if isinstance(r, str):
        try:
            r = json.loads(r)
        except Exception:
            r = {}
    print(json.dumps(r, ensure_ascii=False, indent=1))

    # 若找到 TouchDrag6，点击它
    if 'TouchDrag6' in r:
        sx, sy = r['TouchDrag6']['screen']
        print(f"\n=== 真实点击 TouchDrag6 @ ({sx},{sy}) ===")
        print('点前:', pg.ev(STATE))
        pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseMoved', 'x': sx, 'y': sy})
        pg.cmd('Input.dispatchMouseEvent', {'type': 'mousePressed', 'x': sx, 'y': sy,
                                            'button': 'left', 'clickCount': 1})
        time.sleep(0.08)
        pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseReleased', 'x': sx, 'y': sy,
                                            'button': 'left', 'clickCount': 1})
        for t in (1, 2, 3):
            time.sleep(1)
            print(f'  t+{t}s:', pg.ev(STATE))
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass
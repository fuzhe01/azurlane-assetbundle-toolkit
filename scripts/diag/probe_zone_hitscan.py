"""用页面的命中出口反向扫描，找 touch_drag6/7/8 的屏幕坐标。"""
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

# 先看页面有哪些命中出口
LIST = r"""(function(){
  var ks=Object.keys(window).filter(function(k){return /hit|localhit|LOCALHIT/i.test(k);});
  var o={};
  ks.forEach(function(k){ o[k]=typeof window[k]; });
  return JSON.stringify(o);})()"""

# 用 __L2_LOCALHIT 扫全屏找 touch_drag6/7/8
SCAN = r"""(function(){
  var f=window.__L2_LOCALHIT||window.__l2LocalHit||window.__L2_LOCALHITALL;
  if(typeof f!=='function') return JSON.stringify({err:'NO_HIT_FN',
    keys:Object.keys(window).filter(function(k){return /hit/i.test(k);})});
  var wrap=document.getElementById('l2wrap');
  if(!wrap) return JSON.stringify({err:'NO_WRAP'});
  var r=wrap.getBoundingClientRect();
  var found={};
  var N=48;
  for(var iy=1;iy<N;iy++){
    for(var ix=1;ix<N;ix++){
      var cx=r.left+r.width*ix/N, cy=r.top+r.height*iy/N;
      var h=null;
      try{ h=f(cx,cy); }catch(e){ continue; }
      if(!h) continue;
      var arr=Array.isArray(h)?h:[h];
      for(var k=0;k<arr.length;k++){
        var nm=(typeof arr[k]==='string')?arr[k]:(arr[k]&&(arr[k].name||arr[k].id||arr[k].draw));
        if(!nm) continue;
        if(/TouchDrag[678]$/i.test(nm)||/TouchIdle23$/i.test(nm)){
          if(!found[nm]) found[nm]={n:0,sumx:0,sumy:0};
          found[nm].n++; found[nm].sumx+=cx; found[nm].sumy+=cy;
        }
      }
    }
  }
  var out={};
  Object.keys(found).forEach(function(k){
    var v=found[k];
    out[k]={n:v.n, cx:Math.round(v.sumx/v.n), cy:Math.round(v.sumy/v.n)};
  });
  return JSON.stringify({rect:[r.left,r.top,r.width,r.height], zones:out});})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='scanhit')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(9)
    print('命中出口:', pg.ev(LIST))
    r = pg.ev(SCAN)
    if isinstance(r, str):
        try:
            r = json.loads(r)
        except Exception:
            pass
    print('\n扫描结果:', json.dumps(r, ensure_ascii=False, indent=1))
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass
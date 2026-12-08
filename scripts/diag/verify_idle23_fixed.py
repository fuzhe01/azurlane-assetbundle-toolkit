"""验证 TouchIdle23 现在是否播 idle23（不是默认 idle）。"""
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

RUN = r"""(function(){
  var m=window.__l2ModelRef&&window.__l2ModelRef();
  var mm=m.internalModel.motionManager;
  var wrap=document.getElementById('l2wrap');
  var r=wrap.getBoundingClientRect();
  var f=window.__L2_LOCALHITALL;
  window.__i23={log:[]};
  try{ window.__l2play('idle21'); }catch(e){}
  setTimeout(function(){
    /* 找 TouchIdle23 */
    var pt=null;
    for(var iy=0;iy<=200 && !pt;iy++) for(var ix=0;ix<=300;ix++){
      var cx=r.left+r.width*ix/300, cy=r.top+r.height*iy/200;
      var h=null; try{ h=f(cx,cy); }catch(e){ continue; }
      if(h&&h.length&&h.indexOf('TouchIdle23')>=0){ pt={x:cx,y:cy}; break; }
    }
    if(!pt){ window.__i23.err='NO_ZONE'; window.__i23.done=1; return; }
    window.__i23.at=[Math.round(pt.x),Math.round(pt.y)];
    window.__i23.log.push({tag:'before', g:(mm.state||{}).currentGroup});
    var mk=function(t,b){return new PointerEvent(t,{bubbles:true,cancelable:true,
      clientX:pt.x,clientY:pt.y,pointerId:1,pointerType:'mouse',isPrimary:true,
      button:0,buttons:b,width:1,height:1,pressure:t==='pointerdown'?0.5:0});};
    wrap.dispatchEvent(mk('pointerdown',1));
    setTimeout(function(){ wrap.dispatchEvent(mk('pointerup',0)); },50);
    var k=0;
    var iv=setInterval(function(){
      k++;
      window.__i23.log.push({tag:'t'+k, g:(mm.state||{}).currentGroup});
      if(k>=6){ clearInterval(iv); window.__i23.done=1; }
    }, 500);
  }, 500);
  return 'STARTED';
})()"""

READ = r"""(function(){return JSON.stringify(window.__i23||{})})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='i23verify')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(9)
    print('启动:', pg.ev(RUN))
    for _ in range(30):
        time.sleep(0.5)
        r = pg.ev(READ)
        if isinstance(r, str):
            try:
                r = json.loads(r)
            except Exception:
                continue
        if r.get('done'):
            print('TouchIdle23 位置:', r.get('at'), 'err:', r.get('err'))
            print('\ngroup 序列:')
            for it in (r.get('log') or []):
                print(f"  {it.get('tag'):8s} → {it.get('g')}")
            break
    else:
        print('超时')
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass
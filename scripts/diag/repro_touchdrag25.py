"""复现回归：idle1 下点 TouchDrag25 无反应。

## 数据（ship_l2d_map.json）
```
TouchDrag25: kind="circle", param="touch_drag25", type=2
             at={circle:true, target:1, type:2}
             range=[0,1], mode=1, start_value=0
             ignore_action=1, ignore_react=1
⇒ 状态开关：点一次 → target=1（再点 → 回 start_value=0）
```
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

RUN = r"""(function(){
  var m=window.__l2ModelRef&&window.__l2ModelRef();
  var cm=m.internalModel.coreModel, mm=m.internalModel.motionManager;
  var wrap=document.getElementById('l2wrap');
  var r=wrap.getBoundingClientRect();
  var f=window.__L2_LOCALHITALL;
  window.__t25={log:[]};
  try{ window.__l2play('idle1'); }catch(e){}
  setTimeout(function(){
    window.__t25.group=(mm.state||{}).currentGroup;
    /* 找 TouchDrag25 */
    var pt=null, hits=0;
    for(var iy=0;iy<=200;iy++) for(var ix=0;ix<=300;ix++){
      var cx=r.left+r.width*ix/300, cy=r.top+r.height*iy/200;
      var h=null; try{ h=f(cx,cy); }catch(e){ continue; }
      if(!h||!h.length) continue;
      if(h.indexOf('TouchDrag25')>=0){
        hits++;
        if(!pt) pt={x:cx,y:cy};
      }
    }
    window.__t25.hits=hits;
    window.__t25.at=pt?[Math.round(pt.x),Math.round(pt.y)]:null;
    if(!pt){ window.__t25.err='NO_ZONE'; window.__t25.done=1; return; }
    var g=function(n){try{var i2=cm.getParameterIndex(n);
      return i2>=0?+cm.getParameterValueByIndex(i2).toFixed(2):null;}catch(e){return null}};
    window.__t25.log.push({tag:'before', v:g('touch_drag25'), group:(mm.state||{}).currentGroup});
    var mk=function(t,b){return new PointerEvent(t,{bubbles:true,cancelable:true,
      clientX:pt.x,clientY:pt.y,pointerId:1,pointerType:'mouse',isPrimary:true,
      button:0,buttons:b,width:1,height:1,pressure:t==='pointerdown'?0.5:0});};
    wrap.dispatchEvent(mk('pointerdown',1));
    setTimeout(function(){ wrap.dispatchEvent(mk('pointerup',0)); },50);
    var k=0;
    var iv=setInterval(function(){
      k++;
      window.__t25.log.push({tag:'t'+k, v:g('touch_drag25'), group:(mm.state||{}).currentGroup});
      if(k>=5){ clearInterval(iv); window.__t25.done=1; }
    }, 500);
  }, 500);
  return 'STARTED';
})()"""

READ = r"""(function(){return JSON.stringify(window.__t25||{})})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='t25')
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
            print('idle1 group:', r.get('group'))
            print('TouchDrag25 命中点数:', r.get('hits'), ' 位置:', r.get('at'))
            print('\ntouch_drag25 值变化:')
            for it in (r.get('log') or []):
                print(f"  {it.get('tag'):8s} v={it.get('v')}  group={it.get('group')}")
            break
    else:
        print('超时')
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass
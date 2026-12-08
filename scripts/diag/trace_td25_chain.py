"""直接实测：点击 TouchDrag25 时 onUp 的分派链走到哪一步。

装 hook 抓：
  ① stateFind 是否被调用、返回什么
  ② toggleState 是否被调用
  ③ 参数是否被写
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
  window.__t25b={log:[]};
  try{ window.__l2play('idle1'); }catch(e){}
  setTimeout(function(){
    var pt=null;
    for(var iy=0;iy<=200 && !pt;iy++) for(var ix=0;ix<=300;ix++){
      var cx=r.left+r.width*ix/300, cy=r.top+r.height*iy/200;
      var h=null; try{ h=f(cx,cy); }catch(e){ continue; }
      if(h&&h.length&&h.indexOf('TouchDrag25')>=0){ pt={x:cx,y:cy}; break; }
    }
    if(!pt){ window.__t25b.err='NO_ZONE'; window.__t25b.done=1; return; }
    window.__t25b.at=[Math.round(pt.x),Math.round(pt.y)];
    /* 装 hook：抓 candidateTarget 相关出口 */
    var hk=[];
    var origZH=window.__l2ZoneStateFor;
    if(typeof origZH==='function'){
      window.__l2ZoneStateFor=function(n){
        var v=origZH.apply(this,arguments);
        window.__t25b.log.push({t:'zoneStateFor', n:String(n), v:JSON.stringify(v)});
        return v;
      };
      hk.push('zoneStateFor');
    }
    var origAF=window.__l2ActionFor;
    if(typeof origAF==='function'){
      window.__l2ActionFor=function(n){
        var v=origAF.apply(this,arguments);
        if(String(n).indexOf('25')>=0)
          window.__t25b.log.push({t:'actionFor', n:String(n), v:v?JSON.stringify({a:v.action,ty:v.type,at:v.at}):null});
        return v;
      };
      hk.push('actionFor');
    }
    window.__t25b.hooks=hk;
    var g=function(n){try{var i2=cm.getParameterIndex(n);
      return i2>=0?+cm.getParameterValueByIndex(i2).toFixed(2):null;}catch(e){return null}};
    window.__t25b.log.push({t:'before', v:g('touch_drag25')});
    var mk=function(t,b){return new PointerEvent(t,{bubbles:true,cancelable:true,
      clientX:pt.x,clientY:pt.y,pointerId:1,pointerType:'mouse',isPrimary:true,
      button:0,buttons:b,width:1,height:1,pressure:t==='pointerdown'?0.5:0});};
    wrap.dispatchEvent(mk('pointerdown',1));
    setTimeout(function(){ wrap.dispatchEvent(mk('pointerup',0)); },60);
    setTimeout(function(){
      window.__t25b.log.push({t:'after', v:g('touch_drag25')});
      window.__t25b.done=1;
    }, 800);
  }, 500);
  return 'STARTED';
})()"""

READ = r"""(function(){return JSON.stringify(window.__t25b||{})})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='trace25')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(10)
    print('启动:', pg.ev(RUN))
    for _ in range(20):
        time.sleep(0.5)
        r = pg.ev(READ)
        if isinstance(r, str):
            try:
                r = json.loads(r)
            except Exception:
                continue
        if r.get('done'):
            print('位置:', r.get('at'), ' hooks:', r.get('hooks'))
            print('\n调用链:')
            for it in (r.get('log') or []):
                print(' ', json.dumps(it, ensure_ascii=False)[:200])
            break
    else:
        print('超时')
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass
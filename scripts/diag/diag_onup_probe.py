"""验证 onUp 是否被调用、是否抛异常、stateFind 那一刻的 name 是什么。

## 做法
包一层 window.__l2WrappedUp（页面自己暴露的 onUp 包装版），
在调用前后记录状态，并捕获异常。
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

# 包 onUp：抓调用 + 抓异常 + 抓 name
HOOK = r"""(function(){
  var w=window.__l2WrappedUp;
  window.__up={log:[],calls:0};
  if(typeof w!=='function'){ window.__up.err='NO_WRAPPED_UP'; return 'NO_FN'; }
  window.__upProbe=function(e){
    window.__up.calls++;
    var rec={call:window.__up.calls, x:e.clientX, y:e.clientY};
    try{
      var h=window.__L2_LOCALHIT;
      rec.localHit=h?h(e.clientX,e.clientY):null;
    }catch(err){ rec.hitErr=String(err).slice(0,60); }
    var t0=performance.now();
    try{
      var r=w.call(this,e);
      rec.ok=true;
      rec.ms=Math.round(performance.now()-t0);
      return r;
    }catch(err){
      rec.ok=false;
      rec.err=String(err).slice(0,200);
      rec.ms=Math.round(performance.now()-t0);
      window.__up.log.push(rec);
      throw err;
    }finally{
      if(rec.ok) window.__up.log.push(rec);
    }
  };
  return 'HOOKED';
})()"""

RUN = r"""(function(){
  window.__up=window.__up||{log:[],calls:0};
  var wrap=document.getElementById('l2wrap');
  var r=wrap.getBoundingClientRect();
  var fall=window.__L2_LOCALHITALL;
  var pt=null;
  for(var iy=0;iy<=200 && !pt;iy++) for(var ix=0;ix<=300;ix++){
    var cx=r.left+r.width*ix/300, cy=r.top+r.height*iy/200;
    var h=null; try{ h=fall(cx,cy); }catch(e){ continue; }
    if(h&&h.length&&h.indexOf('TouchDrag25')>=0){ pt={x:cx,y:cy}; break; }
  }
  if(!pt) return 'NO_ZONE';
  window.__up.at=[Math.round(pt.x),Math.round(pt.y)];
  var cm=window.__l2ModelRef().internalModel.coreModel;
  var g=function(n){try{var i2=cm.getParameterIndex(n);
    return i2>=0?+cm.getParameterValueByIndex(i2).toFixed(2):null;}catch(e){return null}};
  window.__up.before=g('touch_drag25');
  var mk=function(t,b){return new PointerEvent(t,{bubbles:true,cancelable:true,
    clientX:pt.x,clientY:pt.y,pointerId:1,pointerType:'mouse',isPrimary:true,
    button:0,buttons:b,width:1,height:1,pressure:t==='pointerdown'?0.5:0});};
  wrap.dispatchEvent(mk('pointerdown',1));
  setTimeout(function(){ wrap.dispatchEvent(mk('pointerup',0)); },60);
  setTimeout(function(){ window.__up.after=g('touch_drag25'); window.__up.done=1; }, 700);
  return 'STARTED';
})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='uphook')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(10)
    pg.ev("(function(){try{window.__l2play('idle1')}catch(e){};return 1})()")
    time.sleep(2)
    # 先装 hook（包住 window 上的引用，但页面用内部 _onUpW，所以要替换 listener）
    # 简化：直接看 __l2WrappedUp 是否存在
    print('包装函数:', pg.ev("(function(){return typeof window.__l2WrappedUp})()"))
    print('错误记录:', pg.ev("(function(){try{return JSON.stringify(window.__l2ErrRec?window.__l2ErrRec('probe','probe'):null)}catch(e){return 'NO_REC'}})()"))
    print('启动:', pg.ev(RUN))
    for _ in range(20):
        time.sleep(0.5)
        r = pg.ev("(function(){return JSON.stringify(window.__up||{})})()")
        if isinstance(r, str):
            try:
                r = json.loads(r)
            except Exception:
                continue
        if r.get('done'):
            print('\n结果:', json.dumps(r, ensure_ascii=False, indent=1)[:1200])
            break
    else:
        print('超时')
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass
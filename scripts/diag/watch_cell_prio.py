"""给 paramExec.put 打桩，抓所有对 touch_drag25 的 put 调用栈。"""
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

# 用 __l2ExecDump 的 cells 里 prio 判断；在这里我们 hook STOGS 的 stateApply 不可行
# 改：直接读 cells 的 prio 变化频率
WATCH = r"""(function(){
  window.__w={samples:[]};
  var n=0;
  function tick(){
    try{
      var f=window.__l2ExecDump;
      if(typeof f==='function'){
        var d=f();
        var c=d&&d['touch_drag25'];
        if(c) window.__w.samples.push({t:Math.round(performance.now()),
                                       v:c.val, p:c.prio});
      }
    }catch(e){}
    if(++n<60) requestAnimationFrame(tick);
    else window.__w.done=1;
  }
  /* 点击 */
  var m=window.__l2ModelRef(), cm=m.internalModel.coreModel;
  var wrap=document.getElementById('l2wrap');
  var r=wrap.getBoundingClientRect();
  var fall=window.__L2_LOCALHITALL;
  var pt=null;
  for(var iy=0;iy<=200 && !pt;iy++) for(var ix=0;ix<=300;ix++){
    var cx=r.left+r.width*ix/300, cy=r.top+r.height*iy/200;
    var h=null; try{ h=fall(cx,cy); }catch(e){ continue; }
    if(h&&h.length&&h.indexOf('TouchDrag25')>=0){ pt={x:cx,y:cy}; break; }
  }
  window.__w.at=pt?[Math.round(pt.x),Math.round(pt.y)]:null;
  if(!pt){ window.__w.err='NO_ZONE'; return 'NO'; }
  var mk=function(t,b){return new PointerEvent(t,{bubbles:true,cancelable:true,
    clientX:pt.x,clientY:pt.y,pointerId:1,pointerType:'mouse',isPrimary:true,
    button:0,buttons:b,width:1,height:1,pressure:t==='pointerdown'?0.5:0});};
  wrap.dispatchEvent(mk('pointerdown',1));
  setTimeout(function(){ wrap.dispatchEvent(mk('pointerup',0)); },50);
  requestAnimationFrame(tick);
  return 'STARTED';
})()"""

READ = r"""(function(){return JSON.stringify(window.__w||{})})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='watchprio')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(10)
    pg.ev("(function(){try{window.__l2play('idle1')}catch(e){};return 1})()")
    time.sleep(2)
    print('启动:', pg.ev(WATCH))
    for _ in range(20):
        time.sleep(0.5)
        r = pg.ev(READ)
        if isinstance(r, str):
            try:
                r = json.loads(r)
            except Exception:
                continue
        if r.get('done') or len(r.get('samples') or []) >= 50:
            ss = r.get('samples') or []
            print('位置:', r.get('at'), '样本数:', len(ss))
            print('\nval/prio 变化:')
            prev = None
            for s in ss:
                key = (s.get('v'), s.get('p'))
                if key != prev:
                    print(f"  t={s.get('t')}  v={s.get('v')}  prio={s.get('p')}")
                    prev = key
            break
    else:
        print('超时')
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass
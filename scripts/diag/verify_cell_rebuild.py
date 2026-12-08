"""验证 cells 是否每帧重建：连续两帧读 cells 的 size 和 touch_drag25 的 prio。

## 判据
- 若 cells 每帧清空重建，且 touch_drag25 的 prio 恒定 30
  ⇒ 每帧都有东西以 30 写入
- 若 prio 变化 ⇒ 说明确实是重建的

## 关键补充
同时读 __l2TwDbg 的 _on（1）与 cell val（0）
⇒ 若 _on=1 但 cell val=0 ⇒ stateApply 写的不是 t._on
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
  var wrap=document.getElementById('l2wrap');
  var r=wrap.getBoundingClientRect();
  var fall=window.__L2_LOCALHITALL;
  window.__x={s:[]};
  var pt=null;
  for(var iy=0;iy<=200 && !pt;iy++) for(var ix=0;ix<=300;ix++){
    var cx=r.left+r.width*ix/300, cy=r.top+r.height*iy/200;
    var h=null; try{ h=fall(cx,cy); }catch(e){ continue; }
    if(h&&h.length&&h.indexOf('TouchDrag25')>=0){ pt={x:cx,y:cy}; break; }
  }
  if(!pt){ window.__x.err='NO_ZONE'; window.__x.done=1; return 'NO'; }
  var mk=function(t,b){return new PointerEvent(t,{bubbles:true,cancelable:true,
    clientX:pt.x,clientY:pt.y,pointerId:1,pointerType:'mouse',isPrimary:true,
    button:0,buttons:b,width:1,height:1,pressure:t==='pointerdown'?0.5:0});};
  wrap.dispatchEvent(mk('pointerdown',1));
  setTimeout(function(){ wrap.dispatchEvent(mk('pointerup',0)); },50);
  var n=0;
  function tick(){
    var o={t:Math.round(performance.now())};
    try{ var d=window.__l2ExecDump&&window.__l2ExecDump();
      o.size=d?Object.keys(d).length:null;
      var c=d&&d['touch_drag25'];
      o.val=c?c.val:null; o.prio=c?c.prio:null; }catch(e){}
    try{ var td=window.__l2TwDbg&&window.__l2TwDbg('touch_drag25');
      o.on=td?td._on:null; o.hasTw=td?td.hasTw:null; }catch(e){}
    window.__x.s.push(o);
    if(++n<25) requestAnimationFrame(tick);
    else window.__x.done=1;
  }
  requestAnimationFrame(tick);
  return 'STARTED';
})()"""

READ = r"""(function(){return JSON.stringify(window.__x||{})})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='cellrebuild')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(10)
    pg.ev("(function(){try{window.__l2play('idle1')}catch(e){};return 1})()")
    time.sleep(2)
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
            print('\n帧采样（size / cell.val / cell.prio / _on / hasTw）:')
            for s in (r.get('s') or []):
                print(f"  t={s.get('t')} size={s.get('size')} "
                      f"val={s.get('val')} prio={s.get('prio')} "
                      f"on={s.get('on')} hasTw={s.get('hasTw')}")
            break
    else:
        print('超时')
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass
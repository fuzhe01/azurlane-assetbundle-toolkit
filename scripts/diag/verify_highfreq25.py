"""终极定位：直接看 stateApply 每帧对 touch_drag25 写了什么。

## 用 __l2TwDbg 的扩展出口 + 连续采样 core 值
判据：click 后 200ms 内 core 值是否出现 >0 的瞬时值
（若出现然后回 0 ⇒ 被覆盖；若从未出现 ⇒ 根本没写）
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

# 页面内：点击 + rAF 高频采样 core 值
RUN = r"""(function(){
  var m=window.__l2ModelRef&&window.__l2ModelRef();
  var cm=m.internalModel.coreModel;
  var wrap=document.getElementById('l2wrap');
  var r=wrap.getBoundingClientRect();
  var fall=window.__L2_LOCALHITALL;
  window.__hi={samples:[],on:[]};
  var pt=null;
  for(var iy=0;iy<=200 && !pt;iy++) for(var ix=0;ix<=300;ix++){
    var cx=r.left+r.width*ix/300, cy=r.top+r.height*iy/200;
    var h=null; try{ h=fall(cx,cy); }catch(e){ continue; }
    if(h&&h.length&&h.indexOf('TouchDrag25')>=0){ pt={x:cx,y:cy}; break; }
  }
  if(!pt){ window.__hi.err='NO_ZONE'; window.__hi.done=1; return 'NO'; }
  window.__hi.at=[Math.round(pt.x),Math.round(pt.y)];
  var ix25=cm.getParameterIndex('touch_drag25');
  /* 点击 */
  var mk=function(t,b){return new PointerEvent(t,{bubbles:true,cancelable:true,
    clientX:pt.x,clientY:pt.y,pointerId:1,pointerType:'mouse',isPrimary:true,
    button:0,buttons:b,width:1,height:1,pressure:t==='pointerdown'?0.5:0});};
  wrap.dispatchEvent(mk('pointerdown',1));
  setTimeout(function(){ wrap.dispatchEvent(mk('pointerup',0)); },50);
  /* rAF 采样 40 帧 */
  var n=0, t0=performance.now();
  function tick(){
    var v=null;
    try{ v=+cm.getParameterValueByIndex(ix25).toFixed(3); }catch(e){}
    /* 也读 _twDbg 的 _on */
    var td=null;
    try{ var f=window.__l2TwDbg; if(typeof f==='function'){
      var d=f('touch_drag25'); if(d) td={on:d._on,hasTw:d.hasTw,ret:d.ret}; } }catch(e){}
    window.__hi.samples.push({ms:Math.round(performance.now()-t0), v:v});
    if(td) window.__hi.on.push({ms:Math.round(performance.now()-t0), ...td});
    if(++n<40) requestAnimationFrame(tick);
    else window.__hi.done=1;
  }
  requestAnimationFrame(tick);
  return 'STARTED';
})()"""

READ = r"""(function(){return JSON.stringify(window.__hi||{})})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='hisample')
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
            print('位置:', r.get('at'))
            print('\ntouch_drag25 的 core 值（40 帧）:')
            vals = [s['v'] for s in (r.get('samples') or [])]
            print(' ', vals)
            print(f'  最大 = {max(v for v in vals if v is not None) if any(v is not None for v in vals) else "N/A"}')
            print('\n_twDbg 的 _on 变化:')
            prev = None
            for s in (r.get('on') or []):
                if s.get('on') != prev:
                    print(f"  {s['ms']:4d}ms  _on={s.get('on')} hasTw={s.get('hasTw')}")
                    prev = s.get('on')
            break
    else:
        print('超时')
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass
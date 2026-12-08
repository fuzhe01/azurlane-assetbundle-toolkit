"""追踪 TouchDrag6 点击的完整分派：为什么播 touch_idle22 而不是 touch_drag6。"""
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

# 装 hook 抓 play 调用 + fireTrigger
HOOK = r"""(function(){
  if(window.__hooked6) return 'ALREADY';
  window.__hooked6=1;
  window.__log6=[];
  var op=window.__l2play;
  if(typeof op==='function'){
    window.__l2play=function(g){
      window.__log6.push({t:'play', g:String(g), at:(new Error()).stack.split('\n')[2]});
      return op.apply(this,arguments);
    };
  }
  return 'HOOKED';})()"""

RUN = r"""(function(){
  var m=window.__l2ModelRef&&window.__l2ModelRef();
  var cm=m.internalModel.coreModel;
  var cv=document.querySelector('#l2wrap canvas');
  var cr=cv.getBoundingClientRect(), W=cv.width, H=cv.height;
  window.__r6={};
  try{ window.__l2play('idle21'); }catch(e){}
  setTimeout(function(){
    /* 用 __L2_HIT 找 TouchDrag6 的实际命中点（细扫局部） */
    var f=window.__L2_HIT;
    var pts=[];
    for(var iy=0;iy<=300;iy++){
      for(var ix=0;ix<=300;ix++){
        var lx=W*ix/300, ly=H*iy/300;
        var h=null; try{ h=f(lx,ly); }catch(e){ continue; }
        var nm=(typeof h==='string')?h:(h&&(h.name||h.id));
        if(nm==='TouchDrag6') pts.push([lx,ly]);
      }
    }
    window.__r6.pts=pts.length;
    if(!pts.length){ window.__r6.err='NO_PTS'; return; }
    /* 取中位点 */
    pts.sort(function(a,b){return a[0]-b[0];});
    var p=pts[Math.floor(pts.length/2)];
    var sx=cr.left+p[0]/W*cr.width, sy=cr.top+p[1]/H*cr.height;
    window.__r6.at={local:[Math.round(p[0]),Math.round(p[1])], screen:[Math.round(sx),Math.round(sy)]};
    /* 这个点命中的所有区 */
    var all=[]; try{ var hh=f(p[0],p[1]);
      if(hh) all=[].concat(hh).map(function(x){return typeof x==='string'?x:(x&&(x.name||x.id));}); }catch(e){}
    window.__r6.hitAll=all;
    /* 点击 */
    var wrap=document.getElementById('l2wrap');
    var mk=function(t,b){return new PointerEvent(t,{bubbles:true,cancelable:true,
      clientX:sx,clientY:sy,pointerId:1,pointerType:'mouse',isPrimary:true,
      button:0,buttons:b,width:1,height:1,pressure:t==='pointerdown'?0.5:0});};
    wrap.dispatchEvent(mk('pointerdown',1));
    setTimeout(function(){ wrap.dispatchEvent(mk('pointerup',0)); },60);
    setTimeout(function(){
      var mm=m.internalModel.motionManager;
      window.__r6.group=(mm.state||{}).currentGroup;
      window.__r6.plays=(window.__log6||[]).slice(-10);
    }, 600);
  }, 300);
  return 'STARTED';
})()"""

READ = r"""(function(){return JSON.stringify(window.__r6||{})})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='hook6')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(9)
    print('hook:', pg.ev(HOOK))
    print('启动:', pg.ev(RUN))
    for _ in range(20):
        time.sleep(0.4)
        r = pg.ev(READ)
        if isinstance(r, str):
            try:
                r = json.loads(r)
            except Exception:
                continue
        if r.get('group'):
            print('\n命中点数:', r.get('pts'), ' 点击点:', r.get('at'))
            print('该点命中的所有区:', r.get('hitAll'))
            print('点击后 group:', r.get('group'))
            print('\nplay 调用栈:')
            for it in (r.get('plays') or []):
                print('  ', it.get('g'), '|', str(it.get('at'))[:100])
            break
    else:
        print('超时')
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass
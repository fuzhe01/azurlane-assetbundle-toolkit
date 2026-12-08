"""复现「第三个符纸不保留」：连续点满三张后，等足够久看是否保留。

## 用户报告
> 「touch_idle21 的第三个符纸没有在动作8之后保留」

## 之前 repro 的问题
我每 2.6 秒点一次，每次点击后立刻 snap。
但 touch_drag8 时长 4.833 秒 ⇒ 第 3 次点击后我只等了 2.6 秒就 snap，
那时还在播 ⇒ 看不出"播完后是否保留"。

## 本脚本
点满 3 次后，**等 8 秒**（touch_drag8 跑完 + 回落），再连续采样。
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
  window.__r8={log:[]};
  try{ window.__l2play('idle21'); }catch(e){}
  setTimeout(function(){
    var pt=null;
    for(var iy=0;iy<=160 && !pt;iy++) for(var ix=0;ix<=240;ix++){
      var cx=r.left+r.width*ix/240, cy=r.top+r.height*iy/160;
      var h=null; try{ h=f(cx,cy); }catch(e){ continue; }
      if(h&&h.length&&h.indexOf('TouchDrag6')>=0){ pt={x:cx,y:cy}; break; }
    }
    if(!pt){ window.__r8.err='NO_ZONE'; window.__r8.done=1; return; }
    window.__r8.at=[Math.round(pt.x),Math.round(pt.y)];
    var g=function(n){try{var i2=cm.getParameterIndex(n);
      return i2>=0?+cm.getParameterValueByIndex(i2).toFixed(2):null;}catch(e){return null}};
    function snap(tag){
      window.__r8.log.push({tag:tag, group:(mm.state||{}).currentGroup,
        p162:g('Param162'),p163:g('Param163'),p164:g('Param164')});
    }
    snap('initial');
    var n=0;
    function click(){
      if(n>=3) return;
      n++;
      var mk=function(t,b){return new PointerEvent(t,{bubbles:true,cancelable:true,
        clientX:pt.x,clientY:pt.y,pointerId:1,pointerType:'mouse',isPrimary:true,
        button:0,buttons:b,width:1,height:1,pressure:t==='pointerdown'?0.5:0});};
      wrap.dispatchEvent(mk('pointerdown',1));
      setTimeout(function(){ wrap.dispatchEvent(mk('pointerup',0)); },50);
      setTimeout(function(){ snap('click'+n); click(); }, 2600);
    }
    click();
    /* 第3次点击后：等 8 秒，每 1.5 秒采一次（覆盖 touch_drag8 的 4.833s + 回落） */
    setTimeout(function(){
      var k=0;
      var iv=setInterval(function(){
        k++;
        snap('after8s+'+k);
        if(k>=6){
          clearInterval(iv); window.__r8.done=1;
        }
      }, 1500);
    }, 2600*3 + 500);
  }, 400);
  return 'STARTED';
})()"""

READ = r"""(function(){return JSON.stringify(window.__r8||{})})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='r8')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(9)
    print('启动:', pg.ev(RUN))
    for _ in range(60):
        time.sleep(0.8)
        r = pg.ev(READ)
        if isinstance(r, str):
            try:
                r = json.loads(r)
            except Exception:
                continue
        if r.get('done'):
            print('点击点:', r.get('at'))
            print('\n完整序列（重点看 after8s+* 是否保留）：')
            for it in (r.get('log') or []):
                print(f"  {it.get('tag'):14s} group={str(it.get('group')):14s} "
                      f"p162={it.get('p162')} p163={it.get('p163')} p164={it.get('p164')}")
            break
    else:
        print('超时')
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass
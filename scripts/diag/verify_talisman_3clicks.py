"""符纸第 2/3 张累加验证：按真实点击序列驱动（重复点 6 的位置）。

## 已知（diag_d7d8_drawable.py 实测）
```
TouchDrag6  bbox=[-2.2,-7.2,3.1,7.3]        ← 在画布内，可点
TouchDrag7  bbox=[-58.2,-526.6,...]         ← y=-526，画布外，点不到
TouchDrag8  bbox=[-24.6,-586.1,...]         ← y=-586，画布外，点不到
⇒ 7/8 不是靠点击触发，由 Param162/164 控制显隐
⇒ 真实交互只能是「重复点 6 的位置」（用户描述：点6播第一张，6播放中点7无效，等6播完再点7）
   而 7 的区不在画布内 ⇒ 实际点到的仍是 6 的位置
```

## 本脚本
在 TouchDrag6 的位置连点 3 次（间隔 2.5s 等动作播完），
验证 Param163 → Param162 → Param164 依次点亮并保留。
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
  window.__seq2={log:[]};
  try{ window.__l2play('idle21'); }catch(e){}
  setTimeout(function(){
    /* 定位 TouchDrag6 */
    var found=null;
    for(var iy=0;iy<=140;iy++) for(var ix=0;ix<=200;ix++){
      var cx=r.left+r.width*ix/200, cy=r.top+r.height*iy/140;
      var h=null; try{ h=f(cx,cy); }catch(e){ continue; }
      if(!h||!h.length) continue;
      for(var k=0;k<h.length;k++){
        if(h[k]==='TouchDrag6'){ found={sx:cx,sy:cy}; break; }
      }
      if(found) break;
    }
    if(!found){ window.__seq2.err='NO_ZONE'; window.__seq2.done=1; return; }
    window.__seq2.at=[Math.round(found.sx),Math.round(found.sy)];
    var g=function(n){try{var i2=cm.getParameterIndex(n);
      return i2>=0?+cm.getParameterValueByIndex(i2).toFixed(2):null;}catch(e){return null}};
    function snap(tag){
      window.__seq2.log.push({tag:tag, group:(mm.state||{}).currentGroup,
        p162:g('Param162'),p163:g('Param163'),p164:g('Param164')});
    }
    snap('initial');
    var clicks=0;
    function clickOnce(){
      if(clicks>=3){ 
        setTimeout(function(){ snap('final'); window.__seq2.done=1; }, 2500);
        return;
      }
      var mk=function(t,b){return new PointerEvent(t,{bubbles:true,cancelable:true,
        clientX:found.sx,clientY:found.sy,pointerId:1,pointerType:'mouse',isPrimary:true,
        button:0,buttons:b,width:1,height:1,pressure:t==='pointerdown'?0.5:0});};
      wrap.dispatchEvent(mk('pointerdown',1));
      setTimeout(function(){ wrap.dispatchEvent(mk('pointerup',0)); },50);
      clicks++;
      setTimeout(function(){ snap('after-click'+clicks); clickOnce(); }, 2600);
    }
    clickOnce();
  }, 400);
  return 'STARTED';
})()"""

READ = r"""(function(){return JSON.stringify(window.__seq2||{})})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='seq2')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(9)
    print('启动:', pg.ev(RUN))
    for _ in range(40):
        time.sleep(0.6)
        r = pg.ev(READ)
        if isinstance(r, str):
            try:
                r = json.loads(r)
            except Exception:
                continue
        if r.get('done'):
            print('点击点:', r.get('at'), ' 错误:', r.get('err'))
            print('\n序列:')
            for it in (r.get('log') or []):
                print(f"  {it.get('tag'):16s} group={str(it.get('group')):14s} "
                      f"p162={it.get('p162')} p163={it.get('p163')} p164={it.get('p164')}")
            break
    else:
        print('超时')
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass
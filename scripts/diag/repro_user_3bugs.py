"""复现用户描述的三个问题：
① 第三个符纸在动作8之后没有保留
② 多次点击判定区8时画面抖动
③ 点 idle21 中的判定区错误地播放了默认 idle

## 关键
用户「能点到判定区8」⇒ 一定有别的东西在生效。
真源数据（ship_l2d.json id=10151116）：
  TouchDrag8: parameter="touch_drag8", focus=1, down=1, type=2, ignore_action=1
`down=1` + `focus=1` 是「拖拽型 + 按下即响」，与 6/7 的纯点击不同。

## 本脚本
连续 5 次点击 TouchDrag6 位置（每次间隔 2.6s），记录：
  · group 序列（看是否抖动 = 频繁切组）
  · p162/163/164（看第三张是否保留）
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
  window.__r5={log:[],groups:[]};
  try{ window.__l2play('idle21'); }catch(e){}
  setTimeout(function(){
    /* 定位 TouchDrag6（唯一在画布内的符纸区） */
    var pt=null;
    for(var iy=0;iy<=160;iy++) for(var ix=0;ix<=240;ix++){
      var cx=r.left+r.width*ix/240, cy=r.top+r.height*iy/160;
      var h=null; try{ h=f(cx,cy); }catch(e){ continue; }
      if(h&&h.length&&h.indexOf('TouchDrag6')>=0){ pt={x:cx,y:cy}; break; }
      if(pt) break;
    }
    if(!pt){ window.__r5.err='NO_ZONE'; window.__r5.done=1; return; }
    window.__r5.at=[Math.round(pt.x),Math.round(pt.y)];
    var g=function(n){try{var i2=cm.getParameterIndex(n);
      return i2>=0?+cm.getParameterValueByIndex(i2).toFixed(2):null;}catch(e){return null}};
    /* 持续监控 group 变化（检测抖动） */
    var lastG='', mon=0;
    function monitor(){
      var cg=String((mm.state||{}).currentGroup||'');
      if(cg!==lastG){
        lastG=cg;
        window.__r5.groups.push({ms:Math.round(performance.now()), g:cg});
      }
      if(++mon<400) requestAnimationFrame(monitor);
    }
    requestAnimationFrame(monitor);

    var n=0;
    function doClick(){
      if(n>=5){
        setTimeout(function(){
          window.__r5.log.push({tag:'final', group:(mm.state||{}).currentGroup,
            p162:g('Param162'),p163:g('Param163'),p164:g('Param164')});
          window.__r5.done=1;
        }, 2600);
        return;
      }
      n++;
      var mk=function(t,b){return new PointerEvent(t,{bubbles:true,cancelable:true,
        clientX:pt.x,clientY:pt.y,pointerId:1,pointerType:'mouse',isPrimary:true,
        button:0,buttons:b,width:1,height:1,pressure:t==='pointerdown'?0.5:0});};
      wrap.dispatchEvent(mk('pointerdown',1));
      setTimeout(function(){ wrap.dispatchEvent(mk('pointerup',0)); },50);
      setTimeout(function(){
        window.__r5.log.push({tag:'click'+n, group:(mm.state||{}).currentGroup,
          p162:g('Param162'),p163:g('Param163'),p164:g('Param164')});
        doClick();
      }, 2600);
    }
    doClick();
  }, 400);
  return 'STARTED';
})()"""

READ = r"""(function(){return JSON.stringify(window.__r5||{})})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='repro5')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(9)
    print('启动:', pg.ev(RUN))
    for _ in range(60):
        time.sleep(0.6)
        r = pg.ev(READ)
        if isinstance(r, str):
            try:
                r = json.loads(r)
            except Exception:
                continue
        if r.get('done'):
            print('点击点:', r.get('at'), 'err:', r.get('err'))
            print('\n点击序列:')
            for it in (r.get('log') or []):
                print(f"  {it.get('tag'):10s} group={str(it.get('group')):14s} "
                      f"p162={it.get('p162')} p163={it.get('p163')} p164={it.get('p164')}")
            gs = r.get('groups') or []
            print(f'\ngroup 切换次数: {len(gs)}')
            if len(gs) <= 20:
                for it in gs:
                    print(f"  {it.get('ms')}ms → {it.get('g')}")
            else:
                print('  （前 12 次）')
                for it in gs[:12]:
                    print(f"  {it.get('ms')}ms → {it.get('g')}")
            break
    else:
        print('超时')
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass
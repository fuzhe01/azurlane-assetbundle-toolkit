"""验证三张符纸的完整累加与保留（6→7→8 序列）。"""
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
  window.__seq={log:[],zones:{}};
  try{ window.__l2play('idle21'); }catch(e){}
  setTimeout(function(){
    /* 定位三个区 */
    var want=['TouchDrag6','TouchDrag7','TouchDrag8'];
    var found={};
    for(var iy=0;iy<=140;iy++) for(var ix=0;ix<=200;ix++){
      var cx=r.left+r.width*ix/200, cy=r.top+r.height*iy/140;
      var h=null; try{ h=f(cx,cy); }catch(e){ continue; }
      if(!h||!h.length) continue;
      for(var k=0;k<h.length;k++){
        var nm=h[k];
        if(want.indexOf(nm)<0) continue;
        if(!found[nm]) found[nm]={n:0,minx:1e9,maxx:-1e9,miny:1e9,maxy:-1e9};
        var v=found[nm]; v.n++;
        if(cx<v.minx)v.minx=cx; if(cx>v.maxx)v.maxx=cx;
        if(cy<v.miny)v.miny=cy; if(cy>v.maxy)v.maxy=cy;
      }
    }
    var z={};
    Object.keys(found).forEach(function(k){
      var v=found[k];
      z[k]={sx:Math.round((v.minx+v.maxx)/2), sy:Math.round((v.miny+v.maxy)/2), n:v.n};
    });
    window.__seq.zones=z;
    /* 依次点 6→7→8，每个等 2.5 秒 */
    var order=['TouchDrag6','TouchDrag7','TouchDrag8'];
    var i=0;
    function next(){
      if(i>=order.length){ window.__seq.done=1; return; }
      var nm=order[i];
      var zz=z[nm];
      var g=function(n){try{var ix2=cm.getParameterIndex(n);
        return ix2>=0?+cm.getParameterValueByIndex(ix2).toFixed(2):null;}catch(e){return null}};
      window.__seq.log.push({step:'before-'+nm, group:(mm.state||{}).currentGroup,
        p162:g('Param162'),p163:g('Param163'),p164:g('Param164')});
      if(zz){
        var wrap2=document.getElementById('l2wrap');
        var mk=function(t,b){return new PointerEvent(t,{bubbles:true,cancelable:true,
          clientX:zz.sx,clientY:zz.sy,pointerId:1,pointerType:'mouse',isPrimary:true,
          button:0,buttons:b,width:1,height:1,pressure:t==='pointerdown'?0.5:0});};
        wrap2.dispatchEvent(mk('pointerdown',1));
        setTimeout(function(){ wrap2.dispatchEvent(mk('pointerup',0)); },50);
      }else{
        window.__seq.log.push({step:'NO_ZONE-'+nm});
      }
      i++;
      setTimeout(function(){
        var g2=function(n){try{var ix3=cm.getParameterIndex(n);
          return ix3>=0?+cm.getParameterValueByIndex(ix3).toFixed(2):null;}catch(e){return null}};
        window.__seq.log.push({step:'after-'+nm, group:(mm.state||{}).currentGroup,
          p162:g2('Param162'),p163:g2('Param163'),p164:g2('Param164')});
        next();
      }, 2500);
    }
    next();
  }, 400);
  return 'STARTED';
})()"""

READ = r"""(function(){return JSON.stringify(window.__seq||{})})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='seq')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(9)
    print('启动:', pg.ev(RUN))
    for _ in range(30):
        time.sleep(0.6)
        r = pg.ev(READ)
        if isinstance(r, str):
            try:
                r = json.loads(r)
            except Exception:
                continue
        if r.get('done'):
            print('\n判定区:', json.dumps(r.get('zones'), ensure_ascii=False))
            print('\n序列:')
            for it in (r.get('log') or []):
                print(f"  {it.get('step'):18s} group={it.get('group')}  "
                      f"p162={it.get('p162')} p163={it.get('p163')} p164={it.get('p164')}")
            break
    else:
        print('超时')
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass
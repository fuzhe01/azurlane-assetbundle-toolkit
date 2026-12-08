"""查 paramExec 的写入优先级：谁在 P_SMOOTH 之后又覆盖了 touch_drag25。

## 已知
- toggleState 执行了（_on: 0→1，pill 显示 ▸ on）
- _tw 被消费了（hasTw: false，说明 k>=1 走完了）
- 但 core 读回的 touch_drag25 仍是 0

## 要查
① paramExec 的优先级表
② 用 __l2ExecDump 看某帧对 touch_drag25 的所有写入
③ 是否有更高优先级的写入覆盖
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

FIND = r"""(function(){
  var wrap=document.getElementById('l2wrap');
  var r=wrap.getBoundingClientRect();
  var fall=window.__L2_LOCALHITALL;
  for(var iy=0;iy<=200;iy++) for(var ix=0;ix<=300;ix++){
    var cx=r.left+r.width*ix/300, cy=r.top+r.height*iy/200;
    var h=null; try{ h=fall(cx,cy); }catch(e){ continue; }
    if(h&&h.length&&h.indexOf('TouchDrag25')>=0)
      return JSON.stringify([Math.round(cx),Math.round(cy)]);
  }
  return '{}';})()"""

# 装 hook：监控 paramExec.put 对 touch_drag25 的所有写入
HOOK = r"""(function(){
  window.__pe={writes:[],enabled:true};
  var m=window.__l2ModelRef&&window.__l2ModelRef();
  var cm=m.internalModel.coreModel;
  /* 直接打桩 core.setParameterValueByIndex / setParameterValueById */
  if(!cm.__l2Patched){
    cm.__l2Patched=1;
    var o1=cm.setParameterValueByIndex.bind(cm);
    cm.setParameterValueByIndex=function(i,v){
      try{
        var pid=String(cm._parameterIds&&cm._parameterIds[i]||'');
        if(/touch_drag2[345]/.test(pid) && window.__pe.enabled){
          window.__pe.writes.push({via:'byIndex', id:pid, v:+Number(v).toFixed(3),
            t:Math.round(performance.now())});
        }
      }catch(e){}
      return o1(i,v);
    };
    var o2=cm.setParameterValueById.bind(cm);
    cm.setParameterValueById=function(id,v){
      try{
        if(/touch_drag2[345]/.test(String(id)) && window.__pe.enabled){
          window.__pe.writes.push({via:'byId', id:String(id), v:+Number(v).toFixed(3),
            t:Math.round(performance.now())});
        }
      }catch(e){}
      return o2(id,v);
    };
  }
  return 'HOOKED';
})()"""

READ = r"""(function(){
  var m=window.__l2ModelRef&&window.__l2ModelRef();
  var cm=m.internalModel.coreModel;
  var o={writes:(window.__pe?window.__pe.writes.slice(-40):[])};
  var g=function(n){try{var i=cm.getParameterIndex(n);
    return i>=0?+cm.getParameterValueByIndex(i).toFixed(3):null;}catch(e){return null}};
  o.v=g('touch_drag25');
  return JSON.stringify(o);})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='pehook')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(10)
    pg.ev("(function(){try{window.__l2play('idle1')}catch(e){};return 1})()")
    time.sleep(2)
    print('装 hook:', pg.ev(HOOK))
    pt = pg.ev(FIND)
    print('坐标:', pt)
    if isinstance(pt, str):
        try:
            pt = json.loads(pt)
        except Exception:
            pt = []
    if isinstance(pt, list) and len(pt) == 2:
        sx, sy = pt
        pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseMoved', 'x': sx, 'y': sy})
        pg.cmd('Input.dispatchMouseEvent', {'type': 'mousePressed', 'x': sx, 'y': sy,
                                            'button': 'left', 'clickCount': 1})
        time.sleep(0.08)
        pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseReleased', 'x': sx, 'y': sy,
                                            'button': 'left', 'clickCount': 1})
        time.sleep(1.5)
        r = pg.ev(READ)
        if isinstance(r, str):
            try:
                r = json.loads(r)
            except Exception:
                r = {}
        print('\n最终 touch_drag25 =', r.get('v'))
        print('\n对 touch_drag2[345] 的写入（最近40条）:')
        for w in (r.get('writes') or [])[:40]:
            print(' ', json.dumps(w, ensure_ascii=False))
        if not r.get('writes'):
            print('  ❌ 一条写入都没有！paramExec 根本没写这个参数')
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass
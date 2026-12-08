"""查 TouchDrag7/8 的 drawable 在模型里是否存在、是否可见。"""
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

DIAG = r"""(function(){
  var m=window.__l2ModelRef&&window.__l2ModelRef();
  if(!m) return JSON.stringify({err:'NO_MODEL'});
  var cm=m.internalModel.coreModel;
  var o={};
  o.drawableCount=cm.getDrawableCount?cm.getDrawableCount():null;
  var want=['TouchDrag6','TouchDrag7','TouchDrag8','TouchIdle23'];
  o.zones={};
  want.forEach(function(nm){
    var di=-1;
    try{ di=cm.getDrawableIndex(nm); }catch(e){}
    if(di<0){ o.zones[nm]={exists:false}; return; }
    var r={exists:true,idx:di};
    try{ r.vis=cm.getDrawableDynamicFlagIsVisible(di); }catch(e){ r.vis=null; }
    try{ r.op=+cm.getDrawableOpacity(di).toFixed(3); }catch(e){ r.op=null; }
    try{ r.vertN=cm.getDrawableVertexCount(di); }catch(e){}
    try{
      var vs=cm.getDrawableVertexPositions(di);
      if(vs&&vs.length>=8){
        var xs=[],ys=[];
        for(var k=0;k<vs.length;k+=2){ xs.push(vs[k]); ys.push(vs[k+1]); }
        r.bbox=[+Math.min.apply(null,xs).toFixed(1),+Math.min.apply(null,ys).toFixed(1),
                +Math.max.apply(null,xs).toFixed(1),+Math.max.apply(null,ys).toFixed(1)];
      }
    }catch(e){}
    o.zones[nm]=r;
  });
  o.group=(m.internalModel.motionManager.state||{}).currentGroup;
  return JSON.stringify(o);})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='d7d8')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(10)
    # ① idle21 状态
    pg.ev("(function(){try{window.__l2play('idle21')}catch(e){};return 1})()")
    time.sleep(2)
    a = pg.ev(DIAG)
    print('[idle21]', a)
    # ② 播 touch_drag7 后
    pg.ev("(function(){try{window.__l2play('touch_drag7')}catch(e){};return 1})()")
    time.sleep(1)
    b = pg.ev(DIAG)
    print('\n[touch_drag7]', b)
    # ③ 播 touch_drag8 后
    pg.ev("(function(){try{window.__l2play('touch_drag8')}catch(e){};return 1})()")
    time.sleep(1)
    c = pg.ev(DIAG)
    print('\n[touch_drag8]', c)
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass
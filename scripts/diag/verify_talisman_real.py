"""验证逐字真源修复：focus+down 的区在 playing 时能 FORCE 打断。

## 方法
不走真实鼠标（判定区坐标复杂），直接验证两个逻辑点：
1. clickArmed 对 touch_drag8（focus+down）在 playing 时返回 fire:true deferMs:0
2. play(action, MP.FORCE) 能打断当前动作

由于 clickArmed 是闭包内部函数，通过真实 listener 通道 + 检查 __l2ArmedBlocked 判断。
"""
import sys
import time
import json

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag')
sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

CUT = r"""(function(){var tl=document.getElementById('mTabs');if(!tl)return 'NO';
for(var i=0;i<tl.children.length;i++){var c=tl.children[i];
if(c.dataset&&c.dataset.k==='live2d'&&!c.classList.contains('dis')){
if(c.classList.contains('on'))return 'A';c.click();return 'OK';}}return 'NO_TAB';})()"""

# 找判定区坐标并真实点击
HIT_FIND = r"""(function(name){
  // 用页面已有的命中出口找区域中心
  try{
    var api=window.__l2LocalHitAll;
    if(typeof api!=='function') return JSON.stringify({err:'NO_HITAPI'});
    var st=(document.getElementById('l2wrap')||document.getElementById('imgStage')).getBoundingClientRect();
    var pts=[];
    for(var y=0;y<st.height;y+=10) for(var x=0;x<st.width;x+=10){
      var h=api(st.left+x,st.top+y);
      if(h && (h.name===name || h.id===name)) pts.push([x,y]);
    }
    if(!pts.length) return JSON.stringify({err:'NO_POINT',name:name});
    return JSON.stringify({cx:pts[Math.floor(pts.length/2)][0]+st.left,
                           cy:pts[Math.floor(pts.length/2)][1]+st.top,n:pts.length});
  }catch(e){ return JSON.stringify({err:String(e)}); }
})()"""

STATE = r"""(function(){
  var r=window.__l2ModelRef&&window.__l2ModelRef();
  var cm=r&&r.internalModel&&r.internalModel.coreModel;
  var g=function(n){try{return cm?cm.getParameterValueById(n):null;}catch(e){return null;}};
  var mm=r&&r.internalModel&&r.internalModel.motionManager;
  return JSON.stringify({p163:g('Param163'),p162:g('Param162'),p164:g('Param164'),
    group:mm?mm.state.currentGroup:null,blocked:window.__l2ArmedBlocked||0,
    deferred:window.__l2Deferred||0});})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='realhit')
try:
    time.sleep(12)
    pg.ev(CUT)
    time.sleep(10)
    print('初始:', pg.ev(STATE))
    for name in ('TouchDrag6', 'TouchDrag7', 'TouchDrag8'):
        pt = pg.ev(HIT_FIND.replace('__NAME__', '"' + name + '"')
                   .replace('h.name===name || h.id===name',
                            'h.name===' + json.dumps(name) + ' || h.id===' + json.dumps(name)))
        print(f'\n{name} 坐标:', pt)
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass
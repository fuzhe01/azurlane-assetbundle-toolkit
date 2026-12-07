"""自查：vis 指纹用 31 倍滚动哈希会不会碰撞导致假阴性。

## 为什么自查
`verify_tv_drivers.py` 的指纹是 `h=(h*31+d+1)>>>0` 遍历 1651 个 drawable 的 vis 布尔。
若两个不同 vis 集合算出同一哈希 ⇒ 假阴性（明明变了却报「没影响」）。

## 判据
1. 用**完整 vis 列表**（不是哈希）重做 A 判据，与哈希版对照
2. 若两者结论一致 ⇒ 哈希没造成假阴性
3. 同时读 `Param68/200` 改的**具体 drawable 索引与名字**，判断是画面还是特效
"""
import json
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag'); sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4'
READY = ("(function(){var m=window.__l2ModelRef&&window.__l2ModelRef();"
         "return (m&&m.internalModel&&m.internalModel.coreModel)?1:0})()")

FREEZE = r"""(function(){
  try{
    var im=window.__l2ModelRef().internalModel;
    try{ im.motionManager.stopAllMotions(); }catch(e){}
    try{ if(im.eyeBlink) im.eyeBlink=false; }catch(e){}
    try{ if(im.breath) im.breath=false; }catch(e){}
    try{ if(im.physics) im.physics=false; }catch(e){}
    try{ im.motionManager.update=function(){}; }catch(e){}
    return 'FROZEN';
  }catch(e){ return 'ERR:'+e; }
})()"""

# 完整 vis 列表 + 名字（不用哈希）
VISFULL = r"""(function(){
  var c=window.__l2ModelRef().internalModel.coreModel;
  var n=c.getDrawableCount(); var ids=c._drawableIds; var out=[];
  for(var d=0;d<n;d++){
    var v=false;
    try{ v=c.getDrawableDynamicFlagIsVisible(d); }catch(e){}
    var nm='';
    try{ nm=ids&&ids[d]?(ids[d].getString?ids[d].getString():String(ids[d])):String(d); }catch(e){}
    out.push([d, v?1:0, nm]);
  }
  return JSON.stringify(out);
})()"""

SETX = r"""(function(pid,v){
  try{
    var c=window.__l2ModelRef().internalModel.coreModel;
    var i=c.getParameterIndex(pid);
    if(i<0) return 'NO';
    c.setParameterValueByIndex(i, v); c.update();
    return +c.getParameterValueByIndex(i).toFixed(3);
  }catch(e){ return 'ERR:'+e; }
})"""

pg = cdp_helper.open_page(URL, win=(1400, 900), tag='visfull')
try:
    time.sleep(9)
    for _ in range(40):
        r = pg.ev("""(function(){
          var tl=document.getElementById('mTabs');
          if(!tl) return 'NO';
          for(var i=0;i<tl.children.length;i++){
            var c=tl.children[i];
            if(c.dataset&&c.dataset.k==='live2d'&&!c.classList.contains('dis')){
              if(c.classList.contains('on')) return 'ALREADY';
              c.click(); return 'OK';
            }
          } return 'NO_TAB';})()""")
        if str(r).strip().strip('"') in ('OK', 'ALREADY', 'NO_TAB'):
            break
        time.sleep(0.5)
    for _ in range(90):
        if str(pg.ev(READY)).strip() in ('1', 'True'):
            break
        time.sleep(1)
    time.sleep(4)
    print('冻结:', pg.ev(FREEZE))
    time.sleep(1.5)

    base = pg.ev(VISFULL)
    if isinstance(base, str):
        base = json.loads(base)
    print(f'基线: {len(base)} 个 drawable')

    print()
    print('=== Param68 / Param200 改的具体 drawable（完整 vis 对比，不用哈希）===')
    for pid, hi in (('Param68', 30), ('Param200', 1)):
        pg.ev(SETX + f'("{pid}",0)')
        time.sleep(0.3)
        a = pg.ev(VISFULL)
        if isinstance(a, str):
            a = json.loads(a)
        pg.ev(SETX + f'("{pid}",{hi})')
        time.sleep(0.3)
        b = pg.ev(VISFULL)
        if isinstance(b, str):
            b = json.loads(b)
        diff = [(x[0], x[2], a[i][1], b[i][1]) for i, x in enumerate(b)
                if a[i][1] != b[i][1]]
        print(f'  {pid} 0→{hi}: vis 变化 {len(diff)} 个')
        for d in diff[:12]:
            print(f'    [{d[0]:4d}] {d[1]:24s} {d[2]} → {d[3]}')
        pg.ev(SETX + f'("{pid}",0)')
        time.sleep(0.2)

    print()
    print('=== p 扫描（完整 vis 对比，不用哈希）===')
    SETP = r"""(function(v){
      var c=window.__l2ModelRef().internalModel.coreModel;
      var i=c.getParameterIndex('touch_drag27');
      if(i<0) return 'NO';
      c.setParameterValueByIndex(i, v); c.update();
      return +c.getParameterValueByIndex(i).toFixed(3);})()"""
    for v in (0, 1, 2, 3, 0):
        pg.ev(SETP + f'({v})')
        time.sleep(0.3)
        s = pg.ev(VISFULL)
        if isinstance(s, str):
            s = json.loads(s)
        diff = [(x[0], x[2], base[i][1], s[i][1]) for i, x in enumerate(s)
                if base[i][1] != s[i][1]]
        print(f'  p={v}: vis 变化 {len(diff)} 个'
              + (f'  {[(d[0], d[1]) for d in diff[:6]]}' if diff else ''))
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass

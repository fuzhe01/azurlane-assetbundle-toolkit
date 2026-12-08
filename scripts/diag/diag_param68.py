"""定位：写 Param68 后为什么立刻读回 0。

## 可能原因
A. `setParameterValueByIndex` 之后 `core.update()` 触发 saveParameters/loadParameters 把值刷回
B. 页面每帧 rAF 的 _writeDefaults 在两次 ev 之间清掉
C. 参数本身被 motion 曲线驱动（value 被曲线覆盖）
D. carry 豁免没生效（_l2PidsOf 里没有 Param68）

## 本探针
在**同一次 ev 里**完成 set + read（避免 rAF 插进来），并打印 _l2PidsOf 里有没有 Param68。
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

pg = cdp_helper.open_page(URL, win=(1400, 900), tag='diag68')
try:
    time.sleep(10)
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
    time.sleep(5)

    print('=== 1. _l2PidsOf 里有 Param68 吗 ===')
    a = pg.ev("""(function(){
      try{
        var arr=(window.__l2InteractivePids?window.__l2InteractivePids():[]);
        return JSON.stringify({total:arr.length,
          has68:arr.indexOf('Param68')>=0,
          has200:arr.indexOf('Param200')>=0,
          has39:arr.indexOf('Param39')>=0,
          sample:arr.slice(0,10)});
      }catch(e){ return JSON.stringify({err:String(e)}); }})()""")
    if isinstance(a, str):
        a = json.loads(a)
    print(' ', a)

    print()
    print('=== 2. 同一次 ev 内 set + read（排除 rAF 干扰）===')
    b = pg.ev("""(function(){
      try{
        var c=window.__l2ModelRef().internalModel.coreModel;
        var i=c.getParameterIndex('Param68');
        var before=c.getParameterValueByIndex(i);
        c.setParameterValueByIndex(i, 30);
        var afterSet=c.getParameterValueByIndex(i);
        c.update();
        var afterUpd=c.getParameterValueByIndex(i);
        return JSON.stringify({idx:i, before:+before.toFixed(2),
          afterSet:+afterSet.toFixed(2), afterUpd:+afterUpd.toFixed(2)});
      }catch(e){ return JSON.stringify({err:String(e)}); }})()""")
    if isinstance(b, str):
        b = json.loads(b)
    print(' ', b)

    print()
    print('=== 3. 再等 1 秒读（看是否被 rAF 清掉）===')
    time.sleep(1)
    c1 = pg.ev("(function(){var c=window.__l2ModelRef().internalModel.coreModel;"
               "var i=c.getParameterIndex('Param68');"
               "return +c.getParameterValueByIndex(i).toFixed(2);})()")
    print(f'  Param68 = {c1}')

    print()
    print('=== 4. 该参数是否被当前 motion 曲线驱动 ===')
    d = pg.ev("""(function(){
      try{
        var mm=window.__l2ModelRef().internalModel.motionManager;
        var cur=mm.playing!==undefined?mm.playing:null;
        var queue=null;
        try{ queue=mm.queueManager&&mm.queueManager._definitions?Object.keys(mm.queueManager._definitions).length:null; }catch(e){}
        return JSON.stringify({playing:String(cur), queue:queue});
      }catch(e){ return JSON.stringify({err:String(e)}); }})()""")
    print(' ', d)

    print()
    print('=== 5. _writeDefaults 是否在跑（看调试计数器）===')
    e = pg.ev("""(function(){
      return JSON.stringify({
        wdvExempt: window.__l2WdvExempt||0,
        pidsTotal: window.__l2PidsTotal||0,
        carryErr: window.__l2PidsCarryErr||null,
        pidsErr: window.__l2InteractivePidsErr||null,
        wdvDbg: window.__l2WdvDbg||null
      });})()""")
    print(' ', e)
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass
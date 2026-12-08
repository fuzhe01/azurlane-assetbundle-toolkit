"""溯源：d27 每帧被谁写回 3。

## 已知
- 直写 _parameterValues 能到 6（probe_repeat_semantics 已证）
- 真实点击后 core 卡 3，target 到 6
- _initOvHold 已含 d27（prio 30）

## 假设
每帧有别的写入源把 d27 写回 3：动作曲线 / _writeDefaults / paramExec 内部 setter / 物理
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

# 装 hook：记录每次 d27 写入的调用栈
HOOK = r"""(function(){
  var r=window.__l2ModelRef&&window.__l2ModelRef();
  if(!r) return 'NO_MODEL';
  var cm=r.internalModel.coreModel;
  if(window.__d27Hook) return 'ALREADY';
  var idx=cm.getParameterIndex('touch_drag27');
  if(idx<0) return 'NO_PARAM';
  window.__d27Log=[];
  window.__d27Hook=1;
  // hook setter
  var orig=cm.setParameterValueByIndex.bind(cm);
  cm.setParameterValueByIndex=function(i,v){
    if(i===idx && window.__d27Log.length<40){
      var st=(new Error()).stack||'';
      var lines=st.split(String.fromCharCode(10)).slice(1,4).join(' | ');
      window.__d27Log.push({t:'idx',v:+v.toFixed(2),st:lines.slice(0,150)});
    }
    return orig(i,v);
  };
  var origId=cm.setParameterValueById.bind(cm);
  cm.setParameterValueById=function(p,v){
    if(p==='touch_drag27' && window.__d27Log.length<40){
      var st=(new Error()).stack||'';
      var lines=st.split(String.fromCharCode(10)).slice(1,4).join(' | ');
      window.__d27Log.push({t:'id',v:+v.toFixed(2),st:lines.slice(0,150)});
    }
    return origId(p,v);
  };
  return 'HOOKED idx='+idx;})()"""

READLOG = r"""(function(){
  var r=window.__l2ModelRef&&window.__l2ModelRef();
  var cm=r&&r.internalModel&&r.internalModel.coreModel;
  var idx=cm?cm.getParameterIndex('touch_drag27'):-1;
  return JSON.stringify({
    core: idx>=0? +cm.getParameterValueByIndex(idx).toFixed(2):null,
    raw: idx>=0&&cm._parameterValues? cm._parameterValues[idx]:null,
    saved: idx>=0&&cm._savedParameters? cm._savedParameters[idx]:null,
    target:(window.__l2DragTarget||{}).touch_drag27,
    log:(window.__d27Log||[]).slice(0,12)
  });})()"""

CLICK = r"""(function(){try{window.__l2ListenerApply(2,{draw:'TouchDrag23'});return 'OK';}
catch(e){return 'ERR:'+e}})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='trace')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(8)
    print('装hook:', pg.ev(HOOK))
    for i in range(5):
        pg.ev(CLICK)
        time.sleep(1.0)
        r = pg.ev(READLOG)
        if isinstance(r, str):
            try:
                r = json.loads(r)
            except Exception:
                pass
        print(f'\n第{i+1}次 core={r.get("core")} raw={r.get("raw")} saved={r.get("saved")} target={r.get("target")}')
        for it in (r.get('log') or [])[:4]:
            print('   ', it.get('t'), it.get('v'), str(it.get('st'))[:110])
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass
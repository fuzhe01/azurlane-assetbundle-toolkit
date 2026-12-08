"""hook paramExec.put，抓 d27 的所有 put 调用栈。"""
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

HOOK = r"""(function(){
  var pe=window.__l2ParamExecRef&&window.__l2ParamExecRef();
  if(!pe||!pe.put) return 'NO_PE';
  if(pe.__putHooked) return 'ALREADY';
  pe.__putHooked=1;
  var orig=pe.put;
  window.__putLog=[];
  pe.put=function(pid,v,prio,blend,delay){
    if(String(pid)==='touch_drag27' && window.__putLog.length<80){
      var st=(new Error()).stack||'';
      var ls=st.split(String.fromCharCode(10));
      var key='';
      for(var i=1;i<ls.length;i++){
        var l=ls[i].trim();
        if(l.indexOf('pe.put')>=0||l.indexOf('__putLog')>=0) continue;
        key=l.replace(/\s+/g,' ').slice(0,120); break;
      }
      window.__putLog.push({v:v, prio:prio, at:key, ts:Date.now()});
    }
    return orig(pid,v,prio,blend,delay);
  };
  return 'HOOKED';})()"""

READ = r"""(function(){
  return JSON.stringify({log:(window.__putLog||[]).slice(-8)});})()"""

CLICK = r"""(function(){try{window.__l2ListenerApply(2,{draw:'TouchDrag23'});return 'OK';}
catch(e){return 'ERR:'+e}})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='putlog')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(9)
    pg.ev("(function(){window.__l2RangePatchRefresh&&window.__l2RangePatchRefresh();return 1})()")
    time.sleep(1)
    print('hook:', pg.ev(HOOK))
    pg.ev(CLICK)
    time.sleep(1.5)
    r = pg.ev(READ)
    if isinstance(r, str):
        try:
            r = json.loads(r)
        except Exception:
            pass
    print('\n一次点击后 d27 的 put 调用:')
    for it in (r.get('log') or []):
        print(f"  v={it.get('v')} prio={it.get('prio')}  {str(it.get('at'))[:110]}")
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass
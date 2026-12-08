"""用 Proxy 监听 actionStatePinsByModel 的写入，抓 d27 的调用栈。

## 为什么 Proxy
前两次改判据都没拦住 ⇒ 我假设的写入路径错了。
Proxy 能抓到**任何** `as['touch_drag27'] = ...` 的赋值，无论从哪条路径来。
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

# 给模型的 pin 对象装 Proxy
HOOK = r"""(function(){
  var m=window.__actionStatePinsByModel;
  if(!m) return 'NO_MAP';
  var key='feiteliekaer_4';
  var cur=m[key];
  if(!cur) return 'NO_MODEL_KEY';
  if(cur.__proxied) return 'ALREADY';
  window.__pinWriteLog=[];
  var p=new Proxy(cur,{
    set:function(t,k,v){
      if(String(k)==='touch_drag27' && window.__pinWriteLog.length<60){
        var st=(new Error()).stack||'';
        var ls=st.split(String.fromCharCode(10));
        var chain=[];
        for(var i=1;i<ls.length && chain.length<5;i++){
          var l=ls[i].trim().replace(/\s+/g,' ');
          if(l.indexOf('Proxy')>=0) continue;
          chain.push(l.slice(0,120));
        }
        window.__pinWriteLog.push({v:v, chain:chain, ts:Date.now()});
      }
      t[k]=v; return true;
    }
  });
  cur.__proxied=1;
  m[key]=p;
  return 'PROXIED';})()"""

READ = r"""(function(){
  var m=window.__actionStatePinsByModel;
  var as=m&&m['feiteliekaer_4'];
  return JSON.stringify({
    log:(window.__pinWriteLog||[]).slice(-6),
    pinD27: as? as['touch_drag27'] : 'NO'
  });})()"""

CLICK = r"""(function(){try{window.__l2ListenerApply(2,{draw:'TouchDrag23'});return 'OK';}
catch(e){return 'ERR:'+e}})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='pinproxy')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(9)
    print('装 Proxy:', pg.ev(HOOK))
    pg.ev(CLICK)
    time.sleep(1.5)
    r = pg.ev(READ)
    if isinstance(r, str):
        try:
            r = json.loads(r)
        except Exception:
            pass
    print('pinD27:', r.get('pinD27'))
    print('\nd27 的 pin 写入栈:')
    for it in (r.get('log') or []):
        print(f"  v={it.get('v')}")
        for c in (it.get('chain') or [])[:4]:
            print(f"     {c}")
        print()
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass
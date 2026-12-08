"""抓每帧对 touch_drag25 的首个 put（用 prio 判断谁在写 30）。

## 已知
- paramExec.put 只在 prio>=cur.prio 时写入
- 当前 cell={val:0, prio:30}
- 我手动 put(20) 被拒

## 手段
hook window.__l2ParamExecPut（页面在 L14222 暴露的公开出口），
记录所有对 touch_drag25 的 put（含 prio 与调用栈）。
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

HOOK = r"""(function(){
  if(window.__putHook) return 'ALREADY';
  window.__putHook=1;
  window.__puts=[];
  var orig=window.__l2ParamExecPut;
  window.__l2ParamExecPut=function(pid,v,prio,blend,delayMs){
    try{
      if(String(pid)==='touch_drag25'){
        var st=(new Error()).stack.split('\n');
        window.__puts.push({v:v, p:prio,
          st:st.slice(1,5).map(function(s){return s.trim().slice(0,100);})});
        if(window.__puts.length>60) window.__puts.shift();
      }
    }catch(e){}
    return orig.apply(this, arguments);
  };
  return 'HOOKED';
})()"""

READ = r"""(function(){
  var o={puts:(window.__puts||[]).slice(-30)};
  try{
    var d=window.__l2ExecDump&&window.__l2ExecDump();
    o.cell=d&&d['touch_drag25'];
  }catch(e){}
  return JSON.stringify(o);})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='puthook')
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
    time.sleep(1.5)
    r = pg.ev(READ)
    if isinstance(r, str):
        try:
            r = json.loads(r)
        except Exception:
            r = {}
    print('\ncell:', json.dumps(r.get('cell'), ensure_ascii=False))
    ps = r.get('puts') or []
    print('\n最近 %d 次 put(touch_drag25):' % len(ps))
    seen = set()
    for p in ps:
        k = (p.get('v'), p.get('p'))
        if k in seen:
            continue
        seen.add(k)
        print(f"  v={p.get('v')} prio={p.get('p')}")
        for s in (p.get('st') or []):
            print(f"      {s}")
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass
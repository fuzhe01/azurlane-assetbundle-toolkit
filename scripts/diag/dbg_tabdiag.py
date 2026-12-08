import sys
import time
import json
sys.path.insert(0, r'D:\azurlane-assetbundle-toolkit\scripts\diag')
sys.path.insert(0, r'D:\azurlane-assetbundle-toolkit\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
from cdp_tab import Tab

t = Tab('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4')
try:
    for wait in (3, 5, 10, 15):
        time.sleep(wait if wait == 3 else wait - prev)
        prev = wait
        print(f'\n=== t+{wait}s ===')
        print('curSkin:', t.ev("(function(){try{return curSkin&&curSkin.key}catch(e){return String(e)}})()"))
        print('tabs:', t.ev(r"""(function(){
          var tl=document.getElementById('mTabs'); if(!tl) return 'NO';
          var a=[];
          for(var i=0;i<tl.children.length;i++){
            var c=tl.children[i]; a.push((c.dataset&&c.dataset.k||'')+':'+
              (c.classList.contains('dis')?'dis':'ok')+(c.classList.contains('on')?'*':''));
          }
          return a.join(' ');})()"""))
finally:
    t.close()
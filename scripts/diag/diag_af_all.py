"""查 ACTION_MAP 里 feiteliekaer_4 的 touchdrag25 键是否存在。"""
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
  var o={};
  /* __l2ActionMapInfo */
  try{
    var f=window.__l2ActionMapInfo;
    if(typeof f==='function'){
      var info=f();
      o.infoType=Array.isArray(info)?'array':typeof info;
      o.infoSample=JSON.stringify(info).slice(0,1500);
    }
  }catch(e){ o.err1=String(e).slice(0,100); }
  /* 逐个 draw 试 __l2ActionFor */
  var names=['TouchDrag16','TouchDrag23','TouchDrag24','TouchDrag25','TouchDrag26','TouchDrag27',
             'TouchDrag30','TouchDrag31','TouchDrag32','TouchDrag33','TouchDrag34','TouchDrag35',
             'TouchDrag6','TouchDrag7','TouchDrag8','TouchIdle23'];
  o.af={};
  names.forEach(function(n){
    try{
      var r=window.__l2ActionFor(n);
      o.af[n]=r?(r.action||'(no action)')+' type='+r.type : null;
    }catch(e){ o.af[n]='ERR'; }
  });
  return JSON.stringify(o, null, 1);})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='afmap')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(10)
    pg.ev("(function(){try{window.__l2play('idle1')}catch(e){};return 1})()")
    time.sleep(2)
    r = pg.ev(DIAG)
    print(r[:3000] if isinstance(r, str) else json.dumps(r, ensure_ascii=False)[:3000])
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass
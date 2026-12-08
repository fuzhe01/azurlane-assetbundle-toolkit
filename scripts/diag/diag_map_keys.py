"""精确诊断：ACTION_MAP['feiteliekaer_4'] 的键里有没有 touchdrag25。"""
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
  /* 直接从 ACTION_MAP 读（它在闭包里，看有没有出口） */
  var ks=Object.keys(window).filter(function(k){return /ACTION_MAP|actionMap/i.test(k);});
  o.exports=ks;
  /* 用 __stateTogglesInfo 看基础层 */
  try{
    var f=window.__stateTogglesInfo;
    if(typeof f==='function'){
      var info=f();
      o.infoType=typeof info;
      o.infoKeys=info?Object.keys(info).slice(0,6):null;
      if(info && info['feiteliekaer_4']){
        var st=info['feiteliekaer_4'];
        o.stCount=Array.isArray(st)?st.length:Object.keys(st).length;
        o.stSample=JSON.stringify(st).slice(0,600);
      }
    }
  }catch(e){ o.infoErr=String(e).slice(0,100); }
  /* __l2ZoneStateFor */
  try{
    var g=window.__l2ZoneStateFor;
    if(typeof g==='function'){
      ['TouchDrag25','TouchDrag23','TouchDrag16'].forEach(function(n){
        try{ o['zs_'+n]=g(n); }catch(e){ o['zs_'+n]='ERR'; }
      });
    }
  }catch(e){}
  return JSON.stringify(o, null, 1);})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='mapkeys')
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
    print(r[:2500] if isinstance(r, str) else json.dumps(r, ensure_ascii=False)[:2500])
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass
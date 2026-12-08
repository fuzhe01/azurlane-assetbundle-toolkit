"""验证 stateFind('TouchDrag25') 是否命中，以及 STOGS 是否已填充。"""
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
  /* normHit 归一化效果 */
  try{
    var f=window.__l2NormHit;
    if(typeof f==='function'){
      o.norm25=f('TouchDrag25');
      o.norm6=f('TouchDrag6');
    }else{ o.normHitExport='none'; }
  }catch(e){}
  /* STOGS 是否可见 */
  try{
    o.stogsInfo=window.__stateTogglesInfo?JSON.stringify(window.__stateTogglesInfo()).slice(0,200):'no';
  }catch(e){}
  /* 有没有 stateFind 出口 */
  var ks=Object.keys(window).filter(function(k){return /stateFind|stogs|STOGS/i.test(k);});
  o.exports=ks;
  /* 试 __l2ClickRule 等 */
  try{ o.clickRule=typeof window.__l2ClickRule; }catch(e){}
  return JSON.stringify(o, null, 1);})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='sf25')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(10)
    pg.ev("(function(){try{window.__l2play('idle1')}catch(e){};return 1})()")
    time.sleep(2)
    print(pg.ev(DIAG))
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass
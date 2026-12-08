"""查 circle 类型的运行时状态：STATE_TOGGLES 是否含 TouchDrag25、点击后是否调用 toggleState。"""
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
  /* ① STATE_TOGGLES 是否含该模型 */
  try{
    var f=window.__l2StateTogglesFor;
    o.hasFn=typeof f;
    if(typeof f==='function') o.st=f('feiteliekaer_4');
  }catch(e){ o.stErr=String(e).slice(0,80); }
  /* ② __l2ActionFor('TouchDrag25') */
  try{ o.am=window.__l2ActionFor&&window.__l2ActionFor('TouchDrag25'); }catch(e){ o.amErr=String(e); }
  /* ③ __l2StateFind */
  try{
    var g=window.__l2StateFind;
    o.sfType=typeof g;
    if(typeof g==='function') o.sf=g('TouchDrag25');
  }catch(e){ o.sfErr=String(e); }
  /* ④ 有没有相关出口 */
  o.exports=Object.keys(window).filter(function(k){
    return /state|toggle|circle/i.test(k) && typeof window[k]==='function';
  }).slice(0,20);
  return JSON.stringify(o, null, 1);})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='st25')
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
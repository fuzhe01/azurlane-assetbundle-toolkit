"""查 TouchDrag6 为什么播成 touch_idle22。"""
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
  var f=window.__l2ActionFor;
  ['TouchDrag6','TouchDrag7','TouchDrag8'].forEach(function(n){
    try{ o[n]=f?f(n):'NO_FN'; }catch(e){ o[n]='ERR:'+e; }
  });
  /* 真源行 */
  try{
    var rows=(window.__l2Rows&&window.__l2Rows())||[];
    ['TouchDrag6','TouchDrag7','TouchDrag8'].forEach(function(n){
      for(var i=0;i<rows.length;i++){
        if(String(rows[i].draw_able_name||'')===n){
          o['row_'+n]={param:rows[i].parameter,type:rows[i].type,
            at:rows[i].at||rows[i].action_trigger,
            action:rows[i].action};
          break;
        }
      }
    });
  }catch(e){}
  /* touch_idle22 是哪来的 */
  try{
    var rows2=(window.__l2Rows&&window.__l2Rows())||[];
    for(var i=0;i<rows2.length;i++){
      var at=rows2[i].at||rows2[i].action_trigger||{};
      if(at && String(at.action||'')==='touch_idle22'){
        o.touch_idle22_src={draw:rows2[i].draw_able_name,type:rows2[i].type,at:at};
        break;
      }
    }
  }catch(e){}
  return JSON.stringify(o);})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='drag6why')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(9)
    r = pg.ev(DIAG)
    if isinstance(r, str):
        try:
            r = json.loads(r)
        except Exception:
            pass
    print(json.dumps(r, ensure_ascii=False, indent=1)[:2500])
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass
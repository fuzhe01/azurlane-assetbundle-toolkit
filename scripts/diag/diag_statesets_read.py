"""查页面是否读到了新补的 state_sets，以及 _truthStateFor 返回什么。"""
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
  /* ① 页面读到的 rows 里有没有 state_sets */
  var rows=null;
  try{ rows=(window.__l2Rows&&window.__l2Rows())||[]; }catch(e){ o.rowsErr=String(e); }
  o.rowCount=rows?rows.length:0;
  if(rows&&rows.length){
    o.fields=Object.keys(rows[0]);
    ['touch_drag6','touch_drag7','touch_drag8'].forEach(function(g){
      for(var i=0;i<rows.length;i++){
        if(String(rows[i].action||'')===g){
          o['row_'+g]={param:rows[i].param,
                       state_sets:rows[i].state_sets===undefined?'UNDEFINED':rows[i].state_sets};
          break;
        }
      }
    });
  }
  /* ② _truthStateFor 是否暴露 */
  o.truthFn=typeof window.__l2TruthStateFor;
  if(typeof window.__l2TruthStateFor==='function'){
    ['touch_drag6','touch_drag7','touch_drag8'].forEach(function(g){
      try{ o['truth_'+g]=window.__l2TruthStateFor(g); }catch(e){ o['truth_'+g]='ERR:'+e; }
    });
  }
  /* ③ stateParams 内容 */
  try{
    var cm=window.__l2ChainModel&&window.__l2ChainModel();
    if(cm){
      o.spCount=Object.keys(cm.state_params||{}).length;
      o.spHas=['Param162','Param163','Param164'].filter(function(p){
        return (cm.state_params||{})[p]; });
    }
  }catch(e){}
  /* ④ pin 表 */
  var as=(window.__actionStatePinsByModel||{})['feiteliekaer_4']||{};
  o.pinFp=Object.keys(as).filter(function(k){return /^Param16[234]$/.test(k);});
  /* ⑤ ASSET_VER 是否变了（缓存） */
  o.assetVer=(typeof ASSET_VER!=='undefined')?String(ASSET_VER):'undef';
  return JSON.stringify(o);})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='statesetsdbg')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(10)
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
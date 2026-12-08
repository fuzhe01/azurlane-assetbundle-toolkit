"""查 TouchIdle23 点击无响应的原因。

## 真源
```
40314364 TouchIdle23: action_trigger = {target=0, action="idle", type=2}
                       action_trigger_active = {idle_focus=1, idle=23, ignore=12项}
⇒ 播的动组是 "idle"，目标 idle23；且带 active 条件
```

## 要查
① 页面的 ACTION_MAP 里 TouchIdle23 是什么（action / target / active）
② 点击后 fireTrigger 走到哪一步被拦
③ 是否有 gate / cooldown / active 条件未实现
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

DIAG = r"""(function(){
  var o={};
  /* ① ACTION_MAP 里 TouchIdle23 的记录 */
  try{
    var f=window.__l2ActionFor;
    if(typeof f==='function'){
      ['TouchIdle23','TouchIdle13','TouchDrag6','TouchDrag8'].forEach(function(n){
        try{ o[n]=f(n); }catch(e){ o[n]='ERR:'+e; }
      });
    }else{ o.actionFor='NOT_EXPOSED'; }
  }catch(e){ o.actionForErr=String(e).slice(0,80); }
  /* ② 真源行（rows） */
  try{
    var rows=(window.__l2Rows&&window.__l2Rows())||[];
    o.rowCount=rows.length;
    ['TouchIdle23','TouchIdle13'].forEach(function(n){
      for(var i=0;i<rows.length;i++){
        var dn=String(rows[i].draw_able_name||'');
        if(dn===n){
          o['row_'+n]={param:rows[i].parameter,type:rows[i].type,
            at:rows[i].at||rows[i].action_trigger,
            ata:rows[i].action_trigger_active||rows[i].ata,
            ignore_action:rows[i].ignore_action};
          break;
        }
      }
    });
  }catch(e){ o.rowsErr=String(e).slice(0,80); }
  /* ③ 门控/冷却状态 */
  try{ o.gateDbg=window.__l2GateDbg||null; }catch(e){}
  try{ o.cdDbg=window.__l2CdDbg||null; }catch(e){}
  try{ o.armedBlocked=window.__l2ArmedBlocked||0; }catch(e){}
  /* ④ stateFind / toggleState 是否命中 */
  try{
    if(typeof window.__l2StateFind==='function'){
      o.stateFind23=window.__l2StateFind('TouchIdle23');
    }
  }catch(e){}
  return JSON.stringify(o);})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='idle23why')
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
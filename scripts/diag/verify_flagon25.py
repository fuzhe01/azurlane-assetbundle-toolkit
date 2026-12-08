"""直接验证 stateApply 里 touch_drag25 的 _flagOn 与 _com.active。

## 假设
_flagOn 在 L15040 找 `r.draw === t.trigger` 的行。
t.trigger = "touchdrag25"（小写无下划线）
r.draw = "TouchDrag25"
String(r.draw).toLowerCase() = "touchdrag25"  ✅ 应该匹配

但 rows 来自 KEY2ROWS_CACHE[sk.key]。
如果该缓存里 draw 字段叫别的名字，或者 at 是字符串 ""，就会 return false。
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
  /* ① 模拟 _flagOn 的查找过程 */
  var rows=(window.__l2Rows&&window.__l2Rows())||[];
  o.rowCount=rows.length;
  var tn='touchdrag25';
  var hit=null;
  for(var i=0;i<rows.length;i++){
    var r=rows[i];
    if(String(r.draw||'').toLowerCase()===tn && r.at && typeof r.at==='object'){
      hit=r; break;
    }
  }
  o.flagOnHit=hit?{draw:hit.draw, atType:hit.at.type, at:hit.at}:null;
  /* ② 若没找到，看 TouchDrag25 行的 draw/at 实际值 */
  for(var j=0;j<rows.length;j++){
    if(/drag25/i.test(String(rows[j].draw||''))){
      o.row25={draw:rows[j].draw, at:rows[j].at, atType:typeof rows[j].at,
               kind:rows[j].kind, param:rows[j].param};
      break;
    }
  }
  /* ③ STOGS 里 touch_drag25 的 trigger */
  var info=window.__stateTogglesInfo?window.__stateTogglesInfo():[];
  var t=info.filter(function(x){return x.id==='touch_drag25';})[0];
  o.stogs25=t||null;
  o.triggerNorm=t?String(t.trigger).toLowerCase():null;
  o.match=(t && hit)? (String(t.trigger).toLowerCase()===String(hit.draw).toLowerCase()) : null;
  return JSON.stringify(o, null, 1);})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='flagon25')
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
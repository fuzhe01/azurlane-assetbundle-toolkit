"""验证页面是否消费 missingInAsset（stale 提示）。

## 判据（DoD 6.5：读载荷不读状态标签）
用一个 stale 组（buleisite_2/touch_idle1，真源陈旧）触发 play()，
看 pill 文本是「无动作（游戏里也没有）」还是「不存在（数据缺口）」。
"""
import json
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag')
sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

# 一个调用内完成：切 tab + 等 + 查表 + 触发 + 读结果
ONE_SHOT = r"""(function(){
  var out={};
  /* ① 表状态 */
  var t=window.__l2GroupStale;
  var m=window.__l2GroupStaleModel;
  out.tblExists=!!t;
  out.model=m||null;
  if(t&&m){
    var r=t[m]||{};
    out.tblTotal=Object.keys(r).length;
    out.tblTouchIdle1=r['touch_idle1'];
    out.tblTouchDrag1=r['touch_drag1'];
  }
  /* ② 触发一个 stale 组 */
  var ret=null;
  try{ ret=window.__l2play?window.__l2play('touch_idle1'):null; }catch(e){ out.playErr=String(e).slice(0,60); }
  out.playRet=String(ret);
  /* ③ 读 pill */
  var p=document.getElementById('l2Hit');
  out.pill=p?p.textContent:null;
  out.stale=window.__l2StaleGroup||null;
  out.missing=window.__l2MissingGroup||null;
  return JSON.stringify(out);
})()"""

CUT = r"""(function(){var tl=document.getElementById('mTabs');
for(var i=0;i<tl.children.length;i++){var c=tl.children[i];
if(c.dataset&&c.dataset.k==='live2d'){
if(!c.classList.contains('on'))c.click();
return 'OK';}}return 'NO';})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=buleisite_2&beh=1',
                          win=(1400, 900), tag='stale1shot')
try:
    time.sleep(26)
    print('切 tab:', pg.ev(CUT))
    time.sleep(20)
    r = pg.ev(ONE_SHOT)
    print('\n一次调用结果:')
    print(r if isinstance(r, str) else json.dumps(r, ensure_ascii=False))
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass
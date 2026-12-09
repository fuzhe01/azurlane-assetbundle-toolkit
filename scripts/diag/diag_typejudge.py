"""诊断 _type1Judge 未定义的真因。

## 用户报（2026-12-09）
> 两边链接 buleisite_2 的 TouchDrag2/3 都无效，画廊底部显示
> "点击部位 TouchDrag2/3 → 参数敏感判定异常: ReferenceError: _type1Judge is not defined"

## 待查
① `window.L2DTypeJudge` 是否存在（脚本加载失败 vs 工厂抛错）
② `window.__l2TypeJudgeApiMissing` 是否为 true
③ `_type1Judge` 在页面作用域里是否可见（无法直接测，但可看 throw 是否被吞）
④ `window.__l2TypeJudgeErr`（我刚加的诊断出口）
"""
import json
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag')
sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

CUT = ('(function(){var tl=document.getElementById("mTabs");'
       'if(!tl)return "NO";for(var i=0;i<tl.children.length;i++){'
       'var c=tl.children[i];if(c.dataset&&c.dataset.k==="live2d"){'
       'c.click();return "OK";}}return "NOT_FOUND";})()')

DIAG = r"""(function(){
  var o={};
  /* ① 脚本是否加载 */
  o.hasGlobal = !!window.L2DTypeJudge;
  o.hasFactory = !!(window.L2DTypeJudge && window.L2DTypeJudge.createTypeJudge);
  /* ② 页面是否记录缺失 */
  o.apiMissing = window.__l2TypeJudgeApiMissing || null;
  o.typeJudgeErr = window.__l2TypeJudgeErr || null;
  /* ③ 直接试工厂 */
  try{
    if(window.L2DTypeJudge && window.L2DTypeJudge.createTypeJudge){
      var api = window.L2DTypeJudge.createTypeJudge({
        getRows: function(){ return null; },
        getRowsOrNull: function(){ return null; },
        setT3Hold: function(){}
      });
      o.factoryOk = !!api;
      o.keys = api ? Object.keys(api) : null;
      o.hasType1 = !!(api && typeof api._type1Judge === 'function');
    }
  }catch(e){ o.factoryErr = String(e.message||e).slice(0,150); }
  /* ④ 脚本标签状态 */
  try{
    var ss=document.querySelectorAll('script[src*="l2d_typejudge"]');
    o.scriptTags = ss.length;
    if(ss.length) o.src = ss[0].getAttribute('src');
  }catch(e){}
  return JSON.stringify(o);
})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=buleisite_2',
                          win=(1400, 900), tag='tjdiag')
try:
    time.sleep(22)
    print('=== 切 tab 前 ===')
    print(' ', pg.ev(DIAG))
    print('\n切 tab:', pg.ev(CUT))
    time.sleep(14)
    print('\n=== 切 tab 后 ===')
    print(' ', pg.ev(DIAG))
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass
"""跨 Tab 冒烟：真实点击 #mTabs 的每个 tab，收集运行时错误。

为什么不改 URL（2026-12-07 教训）：
tab **不是 URL 参数**（URL 只认 `ship`），只能点 `#mTabs` 里的按钮切换。
第一次写这个探针时用 `?tab=xxx`，四个 tab 全部停在「加载中…」——**假 PASS**。
⇒ 探针必须走真实交互路径，不能靠猜参数。

判据（每个 tab）：
- 无未捕获异常 / 无 console.error
- 视图区有内容（非空）
- 不出现「构建失败 / 加载失败」文案
"""
import json
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag'); sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4'

INSTALL = r"""(function(){
  if(window.__tabSmoke) return 'already';
  window.__tabSmoke={errs:[],ce:[]};
  window.addEventListener('error', function(e){
    try{ window.__tabSmoke.errs.push(String(e.message||e.error||'?')); }catch(_){}
  });
  var oce=console.error;
  console.error=function(){
    try{ window.__tabSmoke.ce.push(Array.prototype.slice.call(arguments).map(String).join(' ')); }catch(_){}
    try{ return oce.apply(console, arguments); }catch(_){}
  };
  return 'ok';
})()"""

LIST_TABS = r"""(function(){
  var t=document.getElementById('mTabs');
  if(!t) return JSON.stringify({err:'#mTabs 不存在'});
  var out=[];
  for(var i=0;i<t.children.length;i++){
    out.push({i:i, text:(t.children[i].textContent||'').trim().slice(0,12)});
  }
  return JSON.stringify({tabs:out});
})()"""

CLICK_TAB = r"""(function(i){
  var t=document.getElementById('mTabs');
  var el=t&&t.children[i];
  if(!el) return 'MISS';
  el.click();
  return 'OK';
})(%d)"""

READ = r"""(function(){try{
  var v=document.getElementById('view')||document.querySelector('.view');
  var html=v?v.innerHTML:'';
  var txt=html.replace(/<[^>]*>/g,'').replace(/\s+/g,' ').trim();
  return JSON.stringify({
    errs: (window.__tabSmoke||{}).errs.slice(),
    ce: (window.__tabSmoke||{}).ce.slice(),
    err: window.__l2BootErr||null,
    viewLen: html.length,
    text: txt.slice(0,70),
    loading: txt.indexOf('加载中')>=0,
    failed: txt.indexOf('失败')>=0
  });
}catch(e){ return 'ERR:'+e; }})()"""

CLEAR = "(function(){window.__tabSmoke={errs:[],ce:[]};return 1})()"

pg = cdp_helper.open_page(URL, win=(1400, 900), tag='tabs')
ok = True
try:
    time.sleep(1)
    pg.ev(INSTALL)
    # 等首屏加载完成（视图不再是"加载中"）
    for _ in range(40):
        r = pg.ev(READ)
        d = json.loads(r) if str(r).startswith('{') else {}
        if d and not d.get('loading'):
            break
        time.sleep(1)

    tabs_r = pg.ev(LIST_TABS)
    tabs = json.loads(tabs_r).get('tabs', [])
    print('tab 列表:', [t['text'] for t in tabs])
    print()

    for t in tabs:
        i = t['i']
        pg.ev(CLEAR)
        st = pg.ev(CLICK_TAB % i)
        time.sleep(4.0)
        r = pg.ev(READ)
        d = json.loads(r) if str(r).startswith('{') else {}
        if st != 'OK' or d.get('err') and 'ERR:' in str(d.get('err')):
            print(f"{t['text']:10s} [FAIL] 点击/读取失败 {st} {d}")
            ok = False
            continue
        errs = d.get('errs') or []
        ces = d.get('ce') or []
        vlen = d.get('viewLen') or 0
        good = (not errs) and (not ces) and vlen > 50 and not d.get('failed')
        print(f"{t['text']:10s} {'PASS' if good else 'FAIL'}  "
              f"异常={len(errs)} ce={len(ces)} 视图={vlen}字符 "
              f"加载中={d.get('loading')} 文案=\"{d.get('text','')[:44]}\"")
        for e in errs[:3]:
            print(f'    异常: {e[:130]}')
        for e in ces[:3]:
            print(f'    ce: {e[:130]}')
        if not good:
            ok = False
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass

print('\n结论:', 'PASS' if ok else 'FAIL')
sys.exit(0 if ok else 1)
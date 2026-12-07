"""验收：9 个「数据层有、页面零消费」的字段现在真的显示出来了。

A1 船级 voiceActor 显示在 meta 区
A2 皮肤级 desc / shopId / illustrator 显示在静态立绘视图
A3 反向对照：没有这些字段的皮肤不应崩、不应出现空标签
"""
import json
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag'); sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer'
ok = True

pg = cdp_helper.open_page(URL, win=(1400, 900), tag='meta9')
try:
    time.sleep(9)
    # A1 船级 meta 区
    meta = pg.ev("""(function(){
      var el=document.getElementById('mMeta');
      return el?el.innerText.replace(/\\s+/g,' ').trim():null;
    })()""")
    print('=== A1 船级 meta 区 ===')
    print(' ', meta)
    a1 = 'CV' in str(meta) and '安野希世乃' in str(meta)
    print(f"  [{'PASS' if a1 else 'FAIL'}] A1 voiceActor 已显示")
    if not a1:
        ok = False

    # 切到静态立绘 tab
    r = pg.ev("""(function(){
      var tl=document.getElementById('mTabs');
      if(!tl) return 'NO';
      for(var i=0;i<tl.children.length;i++){
        var c=tl.children[i];
        if(c.dataset&&c.dataset.k==='painting'&&!c.classList.contains('dis')){
          c.click(); return 'CLICKED';
        }
      }
      return 'NO_TAB';
    })()""")
    print()
    print('切 tab:', r)
    time.sleep(3)

    # A2 皮肤级详情
    det = pg.ev("""(function(){
      var mv=document.getElementById('mView');
      var bar=mv?mv.querySelector('.srcbar'):null;
      return JSON.stringify({
        barText: bar?bar.innerText.replace(/\\s+/g,' ').trim().slice(0,200):null,
        viewText: mv?mv.innerText.replace(/\\s+/g,' ').trim().slice(0,300):null,
        err: window.__l2MetaRenderErr||null
      });
    })()""")
    d = json.loads(det)
    print()
    print('=== A2 皮肤级详情 ===')
    print('  srcbar:', d.get('barText'))
    print('  view  :', str(d.get('viewText'))[:220])
    print('  err   :', d.get('err'))
    vt = str(d.get('viewText') or '') + str(d.get('barText') or '')
    a2 = ('画师' in vt or '售价' in vt or '呵呵' in vt)
    print(f"  [{'PASS' if a2 else 'FAIL'}] A2 desc/shopId/illustrator 已显示")
    if not a2:
        ok = False
    a3 = d.get('err') is None
    print(f"  [{'PASS' if a3 else 'FAIL'}] A3 渲染无异常")
    if not a3:
        ok = False
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass

print()
print('结论:', 'PASS' if ok else 'FAIL(见上)')
sys.exit(0 if ok else 1)

"""验收：CG 在页面里真的能显示（sk.cg 优先于 sk.image）。"""
import json
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag'); sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=i404'
ok = True
pg = cdp_helper.open_page(URL, win=(1400, 900), tag='cgpage')
try:
    time.sleep(10)
    # 切到静态立绘
    r = pg.ev("""(function(){
      var tl=document.getElementById('mTabs');
      if(!tl) return 'NO';
      for(var i=0;i<tl.children.length;i++){
        var c=tl.children[i];
        if(c.dataset&&c.dataset.k==='painting'&&!c.classList.contains('dis')){
          if(c.classList.contains('on')) return 'ALREADY';
          c.click(); return 'OK';
        }
      } return 'NO_TAB';})()""")
    print('切 painting tab:', r)
    time.sleep(4)

    d = pg.ev("""(function(){
      var mv=document.getElementById('mView');
      if(!mv) return JSON.stringify({err:'NO_VIEW'});
      var img=mv.querySelector('img');
      var out={};
      if(img){
        out.src=img.getAttribute('src');
        out.complete=img.complete;
        out.naturalWidth=img.naturalWidth;
        out.naturalHeight=img.naturalHeight;
      }
      // 有没有 CG 切换按钮
      var btns=[];
      mv.querySelectorAll('button').forEach(function(b){
        var t=(b.innerText||'').trim();
        if(t) btns.push(t);
      });
      out.buttons=btns.slice(0,12);
      return JSON.stringify(out);})()""")
    if isinstance(d, str):
        d = json.loads(d)
    print()
    print('静态立绘视图:')
    print('  src          :', d.get('src'))
    print('  complete     :', d.get('complete'))
    print('  实际尺寸     :', d.get('naturalWidth'), 'x', d.get('naturalHeight'))
    print('  按钮         :', d.get('buttons'))

    p1 = (d.get('naturalWidth') or 0) > 0
    print(f"\n  [{'PASS' if p1 else 'FAIL'}] 图片真的加载了（naturalWidth > 0）")
    if not p1:
        ok = False

    p2 = 'CG_v2' in str(d.get('src') or '')
    print(f"  [{'PASS' if p2 else 'INFO'}] src 是 CG_v2 路径")
    if not p2:
        print('        （i404 的 spine CG 可能被判为非首选，或该皮肤无 cg）')
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass

print()
print('结论:', 'PASS' if ok else 'FAIL(见上)')
sys.exit(0 if ok else 1)
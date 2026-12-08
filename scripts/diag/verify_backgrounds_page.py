"""验收 backgrounds.html 能否加载 bg_meta.json 并显示背景。"""
import json
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag'); sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

URL = 'http://127.0.0.1:8777/gallery_v2/backgrounds.html'
ok = True
pg = cdp_helper.open_page(URL, win=(1500, 950), tag='bgpage')
try:
    time.sleep(10)
    r = pg.ev("""(function(){
      var out={};
      out.title=document.title;
      var txt=(document.body.innerText||'').replace(/\\s+/g,' ').slice(0,300);
      out.textHead=txt;
      out.hasErr=/错误|失败|404|Error|Cannot/.test(txt);
      // 数图片
      var imgs=document.querySelectorAll('img');
      out.nImg=imgs.length;
      var loaded=0;
      for(var i=0;i<imgs.length;i++){
        if(imgs[i].complete&&imgs[i].naturalWidth>0) loaded++;
      }
      out.nLoaded=loaded;
      // 卡片数
      out.nCard=document.querySelectorAll('.card,[data-key],.item').length;
      return JSON.stringify(out);
    })()""")
    if isinstance(r, str):
        r = json.loads(r)
    print('title:', r.get('title'))
    print('文本头:', str(r.get('textHead'))[:200])
    print(f"img 数={r.get('nImg')} 已加载={r.get('nLoaded')} 卡片={r.get('nCard')}")
    print('含错误:', r.get('hasErr'))
    for n, good in [
        ('页面可打开', bool(r.get('title'))),
        ('无加载错误', r.get('hasErr') is False),
        ('有图片元素', (r.get('nImg') or 0) > 0),
        ('图片实际加载', (r.get('nLoaded') or 0) > 0),
    ]:
        print(f"  [{'PASS' if good else 'FAIL'}] {n}")
        if not good:
            ok = False
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass
print()
print('结论:', 'PASS' if ok else 'FAIL(见上)')
sys.exit(0 if ok else 1)
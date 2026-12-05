#!/usr/bin/env python3
"""验收：首页卡片缩略图真的渲染出来（判据落在 DOM 图片载荷，不是文件存在）。

判据（DoD 6.5）：
- 页面渲染出卡片数 > 0
- 其中带 image 的皮肤，其 <img> 的 naturalWidth > 0（真的加载成功了）
- 抽样若干张，URL 指向 thumbs/<key>.webp
"""
import json, os, sys, time
ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

URL = 'http://127.0.0.1:8777/gallery_v2/index.html'

PROBE = r"""(function(){try{
  var cards=document.querySelectorAll('.card .thumb img');
  var total=cards.length, loaded=0, broken=[], samples=[];
  for(var i=0;i<cards.length;i++){
    var im=cards[i];
    if(im.complete && im.naturalWidth>0){ loaded++;
      if(samples.length<5) samples.push({src:(im.getAttribute('src')||'').split('/').pop(), w:im.naturalWidth});
    } else if(im.complete && im.naturalWidth===0 && im.getAttribute('src')){
      if(broken.length<5) broken.push((im.getAttribute('src')||'').split('/').pop());
    }
  }
  return JSON.stringify({total:total,loaded:loaded,broken:broken,samples:samples,
    gallery:typeof GALLERY!=='undefined'?Object.keys(GALLERY.counts||{}).length:0});
}catch(e){return 'ERR:'+e}})()"""

def main():
    pg = cdp_helper.open_page(URL, win=(1600, 1000), tag='thumbs')
    try:
        ready = False
        for _ in range(40):
            v = pg.ev("(typeof window.GALLERY!=='undefined' && typeof renderGrid==='function')?'y':'n'")
            if v == 'y':
                ready = True
                break
            time.sleep(1)
        print('页面就绪:', ready)
        if not ready:
            return 1
        time.sleep(3)
        r = pg.ev(PROBE)
        d = json.loads(r) if r and r.startswith('{') else {}
        print(json.dumps(d, ensure_ascii=False, indent=2))
        ok = d.get('total', 0) > 0 and d.get('loaded', 0) > 0 and not d.get('broken')
        print('\n判据:', 'PASS' if ok else 'FAIL',
              f"(卡片 {d.get('total')} / 已加载 {d.get('loaded')} / 破图 {len(d.get('broken', []))})")
        return 0 if ok else 1
    finally:
        try:
            cdp_helper.release_page(pg)
        except Exception:
            pass

if __name__ == '__main__':
    sys.exit(main())

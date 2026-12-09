"""验证 onScreen 改用 SCREENIN 后的覆盖率（对比 SCREENOF）。

## 判据
```
SCREENOF 时代：25 个区 onScreen=0（全 null）
SCREENIN 之后：应该大幅提升（页面注释说 no-entry 区只有 SCREENIN 能拿到）
```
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

MODELS = ['aerbien_3', 'lafeier_2', 'ankeleiqi_2']

for mdl in MODELS:
    pg = cdp_helper.open_page(
        'http://127.0.0.1:8777/gallery_v2/index.html?ship=' + mdl,
        win=(1400, 900), tag='sof-' + mdl)
    try:
        time.sleep(16)
        pg.ev(CUT)
        for i in range(35):
            time.sleep(1)
            try:
                if pg.ev('typeof window.__l2play') == 'function' and \
                   pg.ev('!!(window.__l2ModelRef && window.__l2ModelRef())') is True:
                    break
            except Exception:
                pass

        print('\n' + '=' * 66)
        print('模型: %s' % mdl)
        # 强制重算（清缓存）
        pg.ev('delete window.__l2TapGeomCache;')
        t0 = time.time()
        r = pg.ev('(function(){var s=window.__l2HudCollect();'
                  'var a=s.tap.areas||[];'
                  'return JSON.stringify({'
                  'total:a.length,'
                  'onScreen:a.filter(function(x){return x.onScreen}).length,'
                  'whys:(function(){var m={};a.forEach(function(x){'
                  'if(x.why)m[x.why]=(m[x.why]||0)+1});return m})()'
                  '})})()')
        elapsed = time.time() - t0
        d = json.loads(r) if r else {}
        total = d.get('total') or 0
        ons = d.get('onScreen') or 0
        print('  tap 总数 %d，onScreen %d（%.0f%%）  耗时 %.1fs'
              % (total, ons, (100.0 * ons / total if total else 0), elapsed))
        print('  why 分布: %s' % json.dumps(d.get('whys') or {}))

        # 采样前 5 个 onScreen 区的坐标
        sample = pg.ev('(function(){var s=window.__l2HudCollect();'
                       'var a=(s.tap.areas||[]).filter(function(x){return x.onScreen});'
                       'return JSON.stringify(a.slice(0,5).map(function(x){'
                       'return [x.draw,x.cx,x.cy]}))})()')
        print('  前 5 个可点区: %s' % sample)

        # 第二次调用（应命中缓存，很快）
        t1 = time.time()
        pg.ev('window.__l2HudCollect()')
        print('  第二次（缓存命中）耗时 %.2fs' % (time.time() - t1))
    finally:
        try:
            cdp_helper.release_page(pg)
        except Exception:
            pass
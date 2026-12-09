"""逐个核对 NO_INSIDE 区：确认是「真在画布外」还是「检测逻辑问题」。

## 判据
```
对每个 NO_INSIDE 区，读 __L2_SCREENIN 返回的 box + canvas：
  box 与 canvas 无交集       ⇒ 真不可达（数据事实，面板显示"画面外"）
  box 有交集但 why=NO_INSIDE ⇒ 检测漏洞（需要修）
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

PROBE = ('(function(){'
         'var a=(window.__l2Hud&&window.__l2Hud.tap)?window.__l2Hud.tap.areas:[];'
         'var out=[];'
         'for(var i=0;i<a.length;i++){'
         '  var x=a[i];'
         '  if(x.onScreen) continue;'
         '  var raw=null;'
         '  try{ raw=window.__L2_SCREENIN(x.draw); }catch(e){ raw={why:"EXC"}; }'
         '  out.push({draw:x.draw, why:x.why||(raw&&raw.why),'
         '            box:(raw&&raw.box)||null,'
         '            canvas:(raw&&raw.canvas)||null,'
         '            err:x.err||null});'
         '}'
         'return JSON.stringify(out);'
         '})()')

MODEL = 'aerbien_3'
pg = cdp_helper.open_page(
    'http://127.0.0.1:8777/gallery_v2/index.html?ship=' + MODEL,
    win=(1400, 900), tag='noinside')
try:
    time.sleep(18)
    print('切 tab:', pg.ev(CUT))
    for i in range(40):
        time.sleep(1)
        try:
            if pg.ev('typeof window.__l2play') == 'function' and \
               pg.ev('!!(window.__l2ModelRef && window.__l2ModelRef())') is True:
                break
        except Exception:
            pass

    # 清缓存强制重算
    pg.ev('delete window.__l2TapGeomCache;')
    r = pg.ev(PROBE)
    lst = json.loads(r) if r else []
    print()
    print('=== NO_INSIDE 区明细（%d 个）===' % len(lst))
    real_out = 0
    suspicious = []
    for x in lst:
        box = x.get('box')
        canvas = x.get('canvas')
        tag = ''
        if box and canvas and len(box) == 4 and len(canvas) == 2:
            cw, ch = canvas[0], canvas[1]
            # box 与画布 [0,cw]x[0,ch] 是否相交
            inter = (box[2] > 0 and box[0] < cw and box[3] > 0 and box[1] < ch)
            tag = '相交(检测漏洞?)' if inter else '完全在外(数据事实)'
            if not inter:
                real_out += 1
            else:
                suspicious.append(x['draw'])
        elif box:
            tag = 'box 有但无 canvas'
        else:
            tag = '无 box（' + str(x.get('why')) + '）'
        print('  %-16s why=%-12s box=%s %s'
              % (x.get('draw'), x.get('why'), box, tag))
        if x.get('err'):
            print('       err=%s' % x['err'])

    print()
    print('  完全在画布外（数据事实）: %d' % real_out)
    print('  与画布相交（需复查）    : %d  %s' % (len(suspicious), suspicious))
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass
"""验证审核发现：同一页面内只有第一次点击的 circle 区生效。

## 审核员的观察（t2 汇报）
> 同一页面内**只有第一次点击的 circle 区生效**，
> 后续点击的 23/24 全部无效；顺序换成 25→24→23 时连第一次也无效。

## 我之前的测试缺陷
`verify_2324_single.py` 是**每个区新开一个页面**点一次 ⇒ 分别测到 23/24/25 都能 0→1。
但那测的只是「第一次点击」。如果同一页面内后续点击失效，那是**另一个 bug**。

## 本脚本
同一页面内依次点 25 → 24 → 23（各等 1.5 秒），每次点击后读三个参数。
再测反向顺序 23 → 24 → 25。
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

FIND = r"""(function(){
  var wrap=document.getElementById('l2wrap');
  if(!wrap) return JSON.stringify({err:'NO_WRAP'});
  var r=wrap.getBoundingClientRect();
  var fall=window.__L2_LOCALHITALL;
  if(typeof fall!=='function') return JSON.stringify({err:'NO_HIT'});
  var out={};
  var WANT=['TouchDrag23','TouchDrag24','TouchDrag25','TouchDrag16','TouchDrag36','TouchDrag37'];
  for(var wi=0;wi<WANT.length;wi++){
    var want=WANT[wi], got=null;
    for(var iy=0;iy<=200 && !got;iy++){
      for(var ix=0;ix<=300;ix++){
        var cx=r.left+r.width*ix/300, cy=r.top+r.height*iy/200;
        var h=null; try{ h=fall(cx,cy); }catch(e){ continue; }
        if(h&&h.length&&h.indexOf(want)>=0){ got=[Math.round(cx),Math.round(cy)]; break; }
      }
    }
    if(got) out[want]=got;
  }
  return JSON.stringify(out);})()"""

VAL = r"""(function(){
  var m=window.__l2ModelRef&&window.__l2ModelRef();
  if(!m) return JSON.stringify({err:'NO_MODEL'});
  var cm=m.internalModel.coreModel;
  var o={};
  ['touch_drag16','touch_drag23','touch_drag24','touch_drag25','touch_drag36','touch_drag37']
  .forEach(function(n){
    try{ var i=cm.getParameterIndex(n);
      o[n]=i>=0?+cm.getParameterValueByIndex(i).toFixed(3):null; }catch(e){ o[n]=null; }
  });
  var info=window.__stateTogglesInfo?window.__stateTogglesInfo():[];
  o._on={};
  info.forEach(function(t){ if(/drag|YGB/.test(t.id)) o._on[t.id]=t.on; });
  return JSON.stringify(o);})()"""


def run_order(order, pg):
    print(f'\n=== 顺序: {" → ".join(order)} ===')
    for name in order:
        pts = pg.ev(FIND)
        if isinstance(pts, str):
            try:
                pts = json.loads(pts)
            except Exception:
                pts = {}
        if name not in pts:
            print(f'  {name}: ❌ 无坐标')
            continue
        sx, sy = pts[name]
        pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseMoved', 'x': sx, 'y': sy})
        pg.cmd('Input.dispatchMouseEvent', {'type': 'mousePressed', 'x': sx, 'y': sy,
                                            'button': 'left', 'clickCount': 1})
        time.sleep(0.08)
        pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseReleased', 'x': sx, 'y': sy,
                                            'button': 'left', 'clickCount': 1})
        time.sleep(1.5)
        v = pg.ev(VAL)
        print(f'  点 {name:14s} → {v}')


for order in (('TouchDrag25', 'TouchDrag24', 'TouchDrag23'),
              ('TouchDrag23', 'TouchDrag24', 'TouchDrag25')):
    pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                              win=(1400, 900), tag='multi_' + order[0])
    try:
        time.sleep(12)
        for _ in range(30):
            if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
                break
            time.sleep(0.5)
        time.sleep(12)
        pg.ev("(function(){try{window.__l2play('idle1')}catch(e){};return 1})()")
        time.sleep(2)
        print(f'\n初始: {pg.ev(VAL)}')
        run_order(order, pg)
    finally:
        try:
            cdp_helper.release_page(pg)
        except Exception:
            pass
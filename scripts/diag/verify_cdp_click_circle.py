"""用真实 CDP Input.dispatchMouseEvent 点击（不是 JS 派发），验证 TouchDrag25。

## 为什么必须用 CDP
JS `dispatchEvent` 派发的 PointerEvent 是 synthetic，某些代码看 `isTrusted`；
且我之前有多次「JS 派发不生效但 CDP 生效」的先例。

## 判据（DoD 6.5：读载荷不读状态标签）
点击前后 core.getParameterValueById('touch_drag25') 的**差值**。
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
  var out={};
  ['TouchDrag23','TouchDrag24','TouchDrag25','TouchDrag16','TouchDrag36'].forEach(function(want){
    for(var iy=0;iy<=200;iy++) for(var ix=0;ix<=300;ix++){
      var cx=r.left+r.width*ix/300, cy=r.top+r.height*iy/200;
      var h=null; try{ h=fall(cx,cy); }catch(e){ continue; }
      if(h&&h.length&&h.indexOf(want)>=0){
        out[want]=[Math.round(cx),Math.round(cy)];
        return;
      }
    }
  });
  return JSON.stringify(out);})()"""

VAL = r"""(function(){
  var m=window.__l2ModelRef&&window.__l2ModelRef();
  var cm=m.internalModel.coreModel;
  var o={};
  ['touch_drag16','touch_drag23','touch_drag24','touch_drag25','touch_drag36','touch_drag37']
  .forEach(function(n){
    try{ var i=cm.getParameterIndex(n); o[n]=i>=0?+cm.getParameterValueByIndex(i).toFixed(3):null; }
    catch(e){ o[n]=null; }
  });
  return JSON.stringify(o);})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='cdpclick')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(10)
    pg.ev("(function(){try{window.__l2play('idle1')}catch(e){};return 1})()")
    time.sleep(2)

    pts = pg.ev(FIND)
    if isinstance(pts, str):
        try:
            pts = json.loads(pts)
        except Exception:
            pts = {}
    print('可点区:', json.dumps(pts, ensure_ascii=False))

    before = pg.ev(VAL)
    print('点击前:', before)

    for name in ('TouchDrag25', 'TouchDrag24', 'TouchDrag23'):
        if name not in pts:
            print(f'\n{name}: 无坐标，跳过')
            continue
        sx, sy = pts[name]
        print(f'\n=== CDP 真实点击 {name} @ ({sx},{sy}) ===')
        pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseMoved', 'x': sx, 'y': sy})
        pg.cmd('Input.dispatchMouseEvent', {'type': 'mousePressed', 'x': sx, 'y': sy,
                                            'button': 'left', 'clickCount': 1})
        time.sleep(0.08)
        pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseReleased', 'x': sx, 'y': sy,
                                            'button': 'left', 'clickCount': 1})
        time.sleep(1.2)
        print('  点击后:', pg.ev(VAL))
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass
"""单独验证 TouchDrag23：新开页面只点一次。"""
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

VAL = r"""(function(){
  var cm=window.__l2ModelRef().internalModel.coreModel;
  var o={};
  ['touch_drag23','touch_drag24','touch_drag25'].forEach(function(n){
    try{ var i=cm.getParameterIndex(n);
      o[n]=i>=0?+cm.getParameterValueByIndex(i).toFixed(3):null; }catch(e){ o[n]=null; }
  });
  return JSON.stringify(o);})()"""

for name, pt in (('TouchDrag23', (1062, 359)), ('TouchDrag24', (848, 400))):
    pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                              win=(1400, 900), tag='single_' + name)
    try:
        time.sleep(12)
        for _ in range(30):
            if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
                break
            time.sleep(0.5)
        time.sleep(10)
        pg.ev("(function(){try{window.__l2play('idle1')}catch(e){};return 1})()")
        time.sleep(2)
        print(f'=== {name} (新页面) ===')
        print(' 点击前:', pg.ev(VAL))
        sx, sy = pt
        pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseMoved', 'x': sx, 'y': sy})
        pg.cmd('Input.dispatchMouseEvent', {'type': 'mousePressed', 'x': sx, 'y': sy,
                                            'button': 'left', 'clickCount': 1})
        time.sleep(0.08)
        pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseReleased', 'x': sx, 'y': sy,
                                            'button': 'left', 'clickCount': 1})
        time.sleep(1.2)
        print(' 点击后:', pg.ev(VAL))
    finally:
        try:
            cdp_helper.release_page(pg)
        except Exception:
            pass
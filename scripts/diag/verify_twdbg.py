"""用 __l2TwDbg 验证 toggleState 是否真的建立了 _tw。

## 判据
_tw 存在 ⇒ toggleState 被调用过
_tw 为 null ⇒ 从未调用（说明 stateFind 没命中或门控拦了）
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
  var r=wrap.getBoundingClientRect();
  var fall=window.__L2_LOCALHITALL;
  for(var iy=0;iy<=200;iy++) for(var ix=0;ix<=300;ix++){
    var cx=r.left+r.width*ix/300, cy=r.top+r.height*iy/200;
    var h=null; try{ h=fall(cx,cy); }catch(e){ continue; }
    if(h&&h.length&&h.indexOf('TouchDrag25')>=0)
      return JSON.stringify([Math.round(cx),Math.round(cy)]);
  }
  return '{}';})()"""

TWDBG = r"""(function(){
  var f=window.__l2TwDbg;
  if(typeof f!=='function') return JSON.stringify({err:'NO_TWDBG'});
  var o={};
  ['touch_drag16','touch_drag23','touch_drag24','touch_drag25','touch_drag36'].forEach(function(id){
    try{ o[id]=f(id); }catch(e){ o[id]='ERR'; }
  });
  return JSON.stringify(o);})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='twdbg')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(10)
    pg.ev("(function(){try{window.__l2play('idle1')}catch(e){};return 1})()")
    time.sleep(2)
    print('点击前 __l2TwDbg:', pg.ev(TWDBG))
    pt = pg.ev(FIND)
    print('坐标:', pt)
    if isinstance(pt, str):
        try:
            pt = json.loads(pt)
        except Exception:
            pt = []
    if isinstance(pt, list) and len(pt) == 2:
        sx, sy = pt
        print(f'\nCDP 点击 ({sx},{sy})')
        pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseMoved', 'x': sx, 'y': sy})
        pg.cmd('Input.dispatchMouseEvent', {'type': 'mousePressed', 'x': sx, 'y': sy,
                                            'button': 'left', 'clickCount': 1})
        time.sleep(0.08)
        pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseReleased', 'x': sx, 'y': sy,
                                            'button': 'left', 'clickCount': 1})
        time.sleep(1.2)
        print('点击后 __l2TwDbg:', pg.ev(TWDBG))
        print('pill 文本:', pg.ev("(function(){var p=document.getElementById('l2Hit');return p?p.textContent:'NO_PILL'})()"))
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass
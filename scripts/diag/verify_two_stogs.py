"""验证是否有多份 STOGS（renderLive2D 被调用多次）。

## 关键矛盾
__stateTogglesInfo 读 STOGS → touch_drag25: {on:0, tw:false}
__l2TwDbg 也读 STOGS → touch_drag25: {_on:1, hasTw:true}
同一个变量不可能给出两种结果 ⇒ 一定是两份

## 注意
__l2TwDbg 在 L16496 定义，用的是 `STATE_TOGGLES[sk.key]`（不是 STOGS！）
__stateTogglesInfo 在 L10250 定义，用的是 `STOGS`

⇒ 这是**两个不同的数组引用**！
   L16496: const arr = STATE_TOGGLES[sk.key] || [];
   L10250: (STOGS||[])  其中 STOGS = STATE_TOGGLES[sk.key]（L10895 的快照）

如果 toggleState 之后 STATE_TOGGLES[sk.key] 被**重新赋值**，
两份就分叉了。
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

# 打桩：给 STATE_TOGGLES 的 touch_drag25 条目加标记，看两处读到的是否同一对象
MARK = r"""(function(){
  var info=window.__stateTogglesInfo?window.__stateTogglesInfo():[];
  var t=info.filter(function(x){return x.id==='touch_drag25';})[0];
  if(!t) return JSON.stringify({err:'NO_ENTRY'});
  /* 通过 __l2TwDbg 读同一个参数 */
  var f=window.__l2TwDbg;
  var d=typeof f==='function'?f('touch_drag25'):null;
  return JSON.stringify({
    info:{on:t.on, tw:t.tw, owned:t.owned},
    twdbg:d?{on:d._on, hasTw:d.hasTw, dur:d.dur, ret:d.ret}:null,
    same: d? (t.on===d._on && t.tw===d.hasTw) : null
  });})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='twostogs')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(10)
    pg.ev("(function(){try{window.__l2play('idle1')}catch(e){};return 1})()")
    time.sleep(2)
    print('点击前:', pg.ev(MARK))
    # 用 CDP 点击
    pt = pg.ev(r"""(function(){
      var wrap=document.getElementById('l2wrap');
      var r=wrap.getBoundingClientRect();
      var fall=window.__L2_LOCALHITALL;
      for(var iy=0;iy<=200;iy++) for(var ix=0;ix<=300;ix++){
        var cx=r.left+r.width*ix/300, cy=r.top+r.height*iy/200;
        var h=null; try{ h=fall(cx,cy); }catch(e){ continue; }
        if(h&&h.length&&h.indexOf('TouchDrag25')>=0)
          return JSON.stringify([Math.round(cx),Math.round(cy)]);
      }
      return '[]';})()""")
    if isinstance(pt, str):
        try:
            pt = json.loads(pt)
        except Exception:
            pt = []
    if isinstance(pt, list) and len(pt) == 2:
        sx, sy = pt
        pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseMoved', 'x': sx, 'y': sy})
        pg.cmd('Input.dispatchMouseEvent', {'type': 'mousePressed', 'x': sx, 'y': sy,
                                            'button': 'left', 'clickCount': 1})
        time.sleep(0.08)
        pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseReleased', 'x': sx, 'y': sy,
                                            'button': 'left', 'clickCount': 1})
        time.sleep(0.15)
        print('\n点击后 +0.15s:', pg.ev(MARK))
        time.sleep(1.2)
        print('\n点击后 +1.35s:', pg.ev(MARK))
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass
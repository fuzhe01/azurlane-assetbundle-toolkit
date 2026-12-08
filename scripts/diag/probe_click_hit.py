"""查真人首次点击为何不生效：看 (cx,cy) 处 elementFromPoint 是什么。

## 现象
真人鼠标点击「无背景版」按钮坐标 (403,749)，首次不切换；
审核员也观察到"首次点击未生效、二次才切换"。
## 假设
按钮上方有遮挡层（如 .srcbar 的 z-index / 全屏 canvas / 提示条），
第一次点击落在遮挡层上（可能触发关闭），第二次才落到按钮。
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
if(c.dataset&&c.dataset.k==='painting'&&!c.classList.contains('dis')){
if(c.classList.contains('on'))return 'A';c.click();return 'OK';}}return 'NO_TAB';})()"""

HIT = r"""(function(){
  var b=document.querySelector('.srcbar button[data-s="n"]');
  if(!b) return JSON.stringify({err:'NO_BTN'});
  var r=b.getBoundingClientRect();
  var cx=Math.round(r.left+r.width/2), cy=Math.round(r.top+r.height/2);
  var el=document.elementFromPoint(cx,cy);
  var chain=[];
  var e=el;
  while(e && chain.length<6){chain.push(e.tagName+(e.id?'#'+e.id:'')+(e.className&&typeof e.className==='string'?'.'+e.className.split(' ').join('.'):''));e=e.parentElement;}
  return JSON.stringify({
    btnRect:[Math.round(r.left),Math.round(r.top),Math.round(r.width),Math.round(r.height)],
    point:[cx,cy],
    hitTag:el?el.tagName:null,
    hitText:el?(el.innerText||'').trim().slice(0,30):null,
    hitIsButton:el===b,
    hitContainsBtn:el?(el.contains(b) || b.contains(el)):false,
    chain:chain,
    btnOnclick:!!b.onclick,
    btnZ:getComputedStyle(b).zIndex,
    btnVis:getComputedStyle(b).visibility,
    btnOpacity:getComputedStyle(b).opacity
  });})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=ougen_8',
                          win=(1400, 900), tag='hit')
try:
    time.sleep(10)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A', 'NO_TAB'):
            break
        time.sleep(0.5)
    time.sleep(4)
    r = pg.ev(HIT)
    if isinstance(r, str):
        r = json.loads(r)
    print('首次点击前:', json.dumps(r, ensure_ascii=False, indent=1))

    # 真实点击一次
    cx, cy = r['point']
    pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseMoved', 'x': cx, 'y': cy})
    pg.cmd('Input.dispatchMouseEvent', {'type': 'mousePressed', 'x': cx, 'y': cy,
                                        'button': 'left', 'clickCount': 1})
    pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseReleased', 'x': cx, 'y': cy,
                                        'button': 'left', 'clickCount': 1})
    time.sleep(3)
    r2 = pg.ev(HIT)
    if isinstance(r2, str):
        r2 = json.loads(r2)
    print('\n点击后:', json.dumps(r2, ensure_ascii=False, indent=1))
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass
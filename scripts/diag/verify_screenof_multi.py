"""用 __L2_SCREENOF 定位判定区（页面官方出口，专为"点这个区只点这个区"设计）。

## 为什么用它
- `__L2_HIT(vx,vy)` 吃 V 空间，但我手算 V→屏幕 的公式错了（三个区算出同一坐标）
- `__L2_LOCALHITALL(px,py)` 在我某些扫描下返回空
- `__L2_SCREENOF(name)` **内部自己完成扫描 + 换算 + 选点**，直接给屏幕坐标

## 返回结构（源码 L9399-9430）
返回 { x, y, ... } 或 null；内部用 localHit 逐点判，取离边缘最远点。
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

SCREENOF = r"""(function(){
  var f=window.__L2_SCREENOF;
  if(typeof f!=='function') return JSON.stringify({err:'NO_SCREENOF'});
  var o={};
  ['TouchDrag23','TouchDrag24','TouchDrag25','TouchDrag16','TouchDrag36','TouchDrag37'].forEach(function(n){
    try{
      var r=f(n);
      if(!r){ o[n]=null; return; }
      /* 结构可能是 {x,y,area,...} 或 [x,y] */
      /* 实测结构：{n, cx, cy, box:[x0,y0,x1,y1], edge} */
      if(Array.isArray(r)) o[n]={x:r[0], y:r[1]};
      else o[n]={x:(r.cx!==undefined?r.cx:r.x), y:(r.cy!==undefined?r.cy:r.y),
                 n:r.n, box:r.box, edge:r.edge};
    }catch(e){ o[n]='ERR:'+String(e).slice(0,50); }
  });
  return JSON.stringify(o);})()"""

VAL = r"""(function(){
  var m=window.__l2ModelRef&&window.__l2ModelRef();
  var cm=m.internalModel.coreModel;
  var o={};
  ['touch_drag16','touch_drag23','touch_drag24','touch_drag25','touch_drag36','touch_drag37']
  .forEach(function(n){
    try{ var i=cm.getParameterIndex(n);
      o[n]=i>=0?+cm.getParameterValueByIndex(i).toFixed(2):null; }catch(e){ o[n]=null; }
  });
  return JSON.stringify(o);})()"""


def do_click(pg, name, sc):
    if not sc or name not in sc or not sc[name]:
        return f'{name}: ❌ SCREENOF null'
    t = sc[name]
    if isinstance(t, str):
        return f'{name}: ❌ {t}'
    sx, sy = t.get('x'), t.get('y')
    if sx is None or sy is None:
        return f'{name}: ❌ 无坐标'
    pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseMoved', 'x': sx, 'y': sy})
    pg.cmd('Input.dispatchMouseEvent', {'type': 'mousePressed', 'x': sx, 'y': sy,
                                        'button': 'left', 'clickCount': 1})
    time.sleep(0.08)
    pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseReleased', 'x': sx, 'y': sy,
                                        'button': 'left', 'clickCount': 1})
    return f'{name}: 点 ({sx},{sy}) area={t.get("area")}'


for order in (('TouchDrag23', 'TouchDrag24', 'TouchDrag25'),
              ('TouchDrag25', 'TouchDrag24', 'TouchDrag23')):
    pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                              win=(1400, 900), tag='so_' + order[0])
    try:
        time.sleep(12)
        for _ in range(30):
            if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
                break
            time.sleep(0.5)
        time.sleep(12)
        pg.ev("(function(){try{window.__l2play('idle1')}catch(e){};return 1})()")
        time.sleep(2)
        r = pg.ev(SCREENOF)
        if isinstance(r, str):
            try:
                r = json.loads(r)
            except Exception:
                r = {}
        print(f'\n=== 顺序 {" → ".join(order)} ===')
        print(' SCREENOF:', json.dumps(r, ensure_ascii=False))
        print(' 初始:', pg.ev(VAL))
        for name in order:
            print(' ', do_click(pg, name, r))
            time.sleep(1.5)
            print('   →', pg.ev(VAL))
    finally:
        try:
            cdp_helper.release_page(pg)
        except Exception:
            pass
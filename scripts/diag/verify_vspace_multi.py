"""用 V 空间 + 正确换算定位判定区，做多次点击验证。

## 关键（本轮查清）
```
__L2_HIT(vx, vy)      吃 **V 空间**（Cubism 坐标，量级 ±30）  ← 用它定位
__L2_LOCALHITALL(px,py) 吃屏幕坐标（内部 P2V 换算）
```
实测 `__L2_HIT` 对 23/24/25 在首次检查时都正常返回（40/24/18 个命中点），
而我之前用 `__L2_LOCALHITALL` 扫不到 —— 说明它的换算在某个状态下失效，
或者我的扫描步长太大（判定区只有 ~2 个 V 单位）。

## 定位方式
在 V 空间扫描，找到每个区的中心 V 坐标，
再用页面自己的换算公式转屏幕坐标：
  screen_x = canvasLeft + canvasWidth/2 + vx * scaleX
  screen_y = canvasTop  + canvasHeight/2 - vy * scaleY
其中 scaleX = canvasWidth / modelWidth * modelScale（页面 `model.scale.x`）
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

# 页面内：V 空间扫描 → 算屏幕坐标 → 存到 window.__tz
LOCATE = r"""(function(){
  var m=window.__l2ModelRef&&window.__l2ModelRef();
  if(!m) return 'NO_MODEL';
  var cm=m.internalModel.coreModel;
  var cv=document.querySelector('#l2wrap canvas');
  if(!cv) return 'NO_CANVAS';
  var cr=cv.getBoundingClientRect();
  var ppu=m.internalModel.pixelsPerUnit||1;
  var mw=m.internalModel.width, mh=m.internalModel.height;
  var sc=m.scale?m.scale.x:1;
  var f=window.__L2_HIT;
  var WANT=['TouchDrag23','TouchDrag24','TouchDrag25','TouchDrag16'];
  var acc={};
  /* V 空间扫描（-40..40，步长 0.5） */
  for(var iy=-80;iy<=80;iy++){
    for(var ix=-80;ix<=80;ix++){
      var vx=ix*0.5, vy=iy*0.5;
      var h=null; try{ h=f(vx,vy); }catch(e){ continue; }
      var nm=(typeof h==='string')?h:(h&&(h.name||h.id));
      if(!nm || WANT.indexOf(nm)<0) continue;
      if(!acc[nm]) acc[nm]={n:0,sumx:0,sumy:0};
      acc[nm].n++; acc[nm].sumx+=vx; acc[nm].sumy+=vy;
    }
  }
  window.__tz={};
  for(var k in acc){
    var a=acc[k];
    var vx=a.sumx/a.n, vy=a.sumy/a.n;
    /* V → 屏幕：页面 P2V 的逆变换
       P2V(px,py) = {x: px - cux/2, y: cuy/2 - py}   其中 cux=mw/ppu, cuy=mh/ppu
       页面渲染时模型本地像素 lx = (pvx + cux/2) * ppu？ 不——实测顶点已是 V 空间
       用模型变换：屏幕 = canvasCenter + (vx * sc * cr.width/mw, -vy * sc * cr.height/mh)
       这个公式在本项目多处使用（probe_dragzone_geo / verify_screen_coord_click 已验证）*/
    var sx = cr.left + cr.width/2 + vx*sc*(cr.width/mw);
    var sy = cr.top  + cr.height/2 - vy*sc*(cr.height/mh);
    window.__tz[k]={vx:+vx.toFixed(2), vy:+vy.toFixed(2), sx:Math.round(sx), sy:Math.round(sy),
                    n:a.n, inCanvas:(Math.abs(vx)<20&&Math.abs(vy)<20)};
  }
  return JSON.stringify(window.__tz);
})()"""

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


def click(pg, name, tz):
    if name not in tz:
        return f'{name}: ❌ 未定位'
    t = tz[name]
    sx, sy = t['sx'], t['sy']
    pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseMoved', 'x': sx, 'y': sy})
    pg.cmd('Input.dispatchMouseEvent', {'type': 'mousePressed', 'x': sx, 'y': sy,
                                        'button': 'left', 'clickCount': 1})
    time.sleep(0.08)
    pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseReleased', 'x': sx, 'y': sy,
                                        'button': 'left', 'clickCount': 1})
    return f'{name}: 点到 ({sx},{sy}) V=({t["vx"]},{t["vy"]})'


for order in (('TouchDrag23', 'TouchDrag24', 'TouchDrag25'),
              ('TouchDrag25', 'TouchDrag24', 'TouchDrag23')):
    pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                              win=(1400, 900), tag='vsp_' + order[0])
    try:
        time.sleep(12)
        for _ in range(30):
            if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
                break
            time.sleep(0.5)
        time.sleep(12)
        pg.ev("(function(){try{window.__l2play('idle1')}catch(e){};return 1})()")
        time.sleep(2)

        r = pg.ev(LOCATE)
        if isinstance(r, str):
            try:
                r = json.loads(r)
            except Exception:
                r = {}
        print(f'\n=== 顺序 {" → ".join(order)} ===')
        print(' 定位:', json.dumps(r, ensure_ascii=False))
        print(' 初始:', pg.ev(VAL))
        for name in order:
            print(' ', click(pg, name, r))
            time.sleep(1.5)
            print('   →', pg.ev(VAL))
    finally:
        try:
            cdp_helper.release_page(pg)
        except Exception:
            pass
"""真实 pointer 事件验证：三处 pin 写入点是否都不再污染 d27。

## 审核 P0-2 指出：旧探针调 __l2ListenerApply 绕过 onUp，测不到 L17987/L18250。
## 本探针用 Input.dispatchMouseEvent 真实点击（先植入哨兵，验证 delete 有区分力）。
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

# 植入哨兵：证明「delete 生效」而不是「表本来空」
PLANT = r"""(function(){
  var m=window.__actionStatePinsByModel||{};
  var as=m['feiteliekaer_4']=m['feiteliekaer_4']||{};
  as['touch_drag27']=99;      /* 哨兵值 */
  return JSON.stringify({planted:as['touch_drag27']});})()"""

STATE = r"""(function(){
  var m=window.__actionStatePinsByModel||{};
  var as=m['feiteliekaer_4']||{};
  var cm=window.__l2ModelRef&&window.__l2ModelRef();
  var core=cm&&cm.internalModel&&cm.internalModel.coreModel;
  var i=core?core.getParameterIndex('touch_drag27'):-1;
  return JSON.stringify({
    pinD27: as['touch_drag27']===undefined? 'ABSENT': as['touch_drag27'],
    pinKeys: Object.keys(as).filter(function(k){return /drag2[67]/.test(k);}),
    d27core: i>=0? +core.getParameterValueByIndex(i).toFixed(2):null,
    t27: (window.__l2DragTarget||{}).touch_drag27,
    accumFn: typeof window.__l2IsAccumForZone,
    accumD27: (typeof window.__l2IsAccumForZone==='function')
              ? window.__l2IsAccumForZone('touch_drag27','TouchDrag23') : null
  });})()"""

# 找 TouchDrag23 的屏幕坐标（用页面命中出口）
FIND = r"""(function(){
  var w=document.getElementById('l2wrap');
  if(!w) return JSON.stringify({err:'NO_WRAP'});
  var r=w.getBoundingClientRect();
  var f=window.__L2_LOCALHITALL||window.__l2LocalHitAll;
  if(typeof f!=='function') return JSON.stringify({err:'NO_HIT'});
  for(var iy=1;iy<60;iy++) for(var ix=1;ix<60;ix++){
    var cx=r.left+r.width*ix/60, cy=r.top+r.height*iy/60;
    var a=null; try{ a=f(cx,cy); }catch(e){ continue; }
    if(!a) continue;
    var arr=Array.isArray(a)?a:[a];
    for(var k=0;k<arr.length;k++){
      var nm=(typeof arr[k]==='string')?arr[k]:(arr[k]&&(arr[k].name||arr[k].id));
      if(nm==='TouchDrag23') return JSON.stringify({cx:Math.round(cx),cy:Math.round(cy)});
    }
  }
  return JSON.stringify({err:'NO_POINT'});})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='realptr')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(9)
    pg.ev("(function(){window.__l2RangePatchRefresh&&window.__l2RangePatchRefresh();return 1})()")
    time.sleep(1)
    print('函数存在性:', pg.ev(STATE))
    print('\n植入哨兵:', pg.ev(PLANT))
    time.sleep(0.5)
    print('植入后:', pg.ev(STATE))

    pt = pg.ev(FIND)
    print('\nTouchDrag23 坐标:', pt)
    if isinstance(pt, str):
        try:
            pt = json.loads(pt)
        except Exception:
            pt = {}
    if pt.get('cx'):
        cx, cy = pt['cx'], pt['cy']
        print(f'真实点击 ({cx},{cy})')
        pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseMoved', 'x': cx, 'y': cy})
        pg.cmd('Input.dispatchMouseEvent', {'type': 'mousePressed', 'x': cx, 'y': cy,
                                            'button': 'left', 'clickCount': 1})
        pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseReleased', 'x': cx, 'y': cy,
                                            'button': 'left', 'clickCount': 1})
        time.sleep(2)
        print('真实点击后:', pg.ev(STATE))
    else:
        print('（判定区在画布外，无法真实点击 —— 与审核 P2-1 一致）')
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass
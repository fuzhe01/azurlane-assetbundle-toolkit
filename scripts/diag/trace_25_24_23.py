"""追踪 25→24→23 顺序中 touch_drag25 被翻回 0 的时刻。

## 现象
点 25 → touch_drag25=1
点 24 → touch_drag25=0（被翻回！）且 touch_drag24 也没变 1
点 23 → touch_drag23=1

而 23→24→25 顺序全部正常。

## 假设
① 点 24 的坐标在「25 已开」状态下变成了别的东西（画面因 25=1 而改变）
② `touch_drag24` 的 offValue 恰好是 1？不——range [0,1]，off=0
③ 25 和 24 是互斥的（同一时刻只能一个为 1）

## 本脚本
每点一次都：读 SCREENOF 重新定位 + 读 localHit 确认 + 读参数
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

PROBE = r"""(function(){
  var m=window.__l2ModelRef&&window.__l2ModelRef();
  var cm=m.internalModel.coreModel;
  var o={params:{}, zones:{}};
  ['touch_drag23','touch_drag24','touch_drag25'].forEach(function(n){
    try{ var i=cm.getParameterIndex(n);
      o.params[n]=i>=0?+cm.getParameterValueByIndex(i).toFixed(2):null; }catch(e){}
  });
  ['TouchDrag23','TouchDrag24','TouchDrag25'].forEach(function(n){
    var s=window.__L2_SCREENOF?window.__L2_SCREENOF(n):null;
    if(!s||!s.cx){ o.zones[n]=null; return; }
    var hit=window.__L2_LOCALHIT?window.__L2_LOCALHIT(s.cx,s.cy):null;
    o.zones[n]={sc:[s.cx,s.cy], hit:hit, n:s.n};
  });
  o.group=(m.internalModel.motionManager.state||{}).currentGroup;
  return JSON.stringify(o);})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='trace252423')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(12)
    pg.ev("(function(){try{window.__l2play('idle1')}catch(e){};return 1})()")
    time.sleep(2)

    def show(tag):
        r = pg.ev(PROBE)
        if isinstance(r, str):
            try:
                r = json.loads(r)
            except Exception:
                r = {}
        z = r.get('zones') or {}
        print(f'\n{tag}')
        print('  params:', r.get('params'), ' group:', r.get('group'))
        for n in ('TouchDrag23', 'TouchDrag24', 'TouchDrag25'):
            zz = z.get(n)
            print(f'  {n:14s} sc={zz.get("sc") if zz else None} '
                  f'hit={zz.get("hit") if zz else None}')

    show('初始')
    for name in ('TouchDrag25', 'TouchDrag24', 'TouchDrag23'):
        r = pg.ev(f"""(function(){{
          var s=window.__L2_SCREENOF('{name}');
          return s&&s.cx?JSON.stringify([s.cx,s.cy]):'[]';
        }})()""")
        if isinstance(r, str):
            try:
                r = json.loads(r)
            except Exception:
                r = []
        if not (isinstance(r, list) and len(r) == 2):
            print(f'\n点 {name}: ❌ 无 SCREENOF')
            continue
        sx, sy = r
        # 点击前确认命中
        hit = pg.ev(f"(function(){{return window.__L2_LOCALHIT?window.__L2_LOCALHIT({sx},{sy}):null}})()")
        print(f'\n点 {name} @ ({sx},{sy})  点击前命中={hit}')
        pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseMoved', 'x': sx, 'y': sy})
        pg.cmd('Input.dispatchMouseEvent', {'type': 'mousePressed', 'x': sx, 'y': sy,
                                            'button': 'left', 'clickCount': 1})
        time.sleep(0.08)
        pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseReleased', 'x': sx, 'y': sy,
                                            'button': 'left', 'clickCount': 1})
        time.sleep(1.5)
        show(f'点 {name} 之后')
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass
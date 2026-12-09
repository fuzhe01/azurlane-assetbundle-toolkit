"""复现审核员的 P0 指控（重写版，避免转义陷阱）。

## 审核员的判据（t1 reject）
① 同帧读 `cell.val` 与 `core`，要求 `cell.val===_on && core===_on`
② 先证点击真通：`__stateTogglesInfo()` 的 `on` 翻转 + pill 文本
③ CDP `Input.dispatchMouseEvent` 走真实 pointer 入口

## 关键前置（上一版失败的原因）
页面加载后 group='idle'（不是 idle1），此时 TouchDrag25 **没有几何**。
必须先播 idle1 并**确认 group 真的是 idle1**，才能定位。
"""
import json
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag')
sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

CUT = ('(function(){var tl=document.getElementById("mTabs");'
       'if(!tl)return "NO";for(var i=0;i<tl.children.length;i++){'
       'var c=tl.children[i];if(c.dataset&&c.dataset.k==="live2d"){'
       'c.click();return "OK";}}return "NOT_FOUND";})()')

PLAY_IDLE1 = "(function(){try{window.__l2play('idle1')}catch(e){};return 1})()"

GROUP = ('(function(){try{var m=window.__l2ModelRef();'
         'return m?String(m.internalModel.motionManager.state.currentGroup||""):""}'
         'catch(e){return ""}})()')

# 一次调用读全部（同帧）
TRIPLE = r"""(function(){
  var o={};
  try{
    var d=window.__l2ExecDump&&window.__l2ExecDump();
    var c=d&&d['touch_drag25'];
    o.cell=c?{val:c.val,prio:c.prio}:null;
  }catch(e){}
  try{
    var m=window.__l2ModelRef();
    var cm=m.internalModel.coreModel;
    var i=cm.getParameterIndex('touch_drag25');
    o.core=i>=0?+cm.getParameterValueByIndex(i).toFixed(4):null;
    o.group=String((m.internalModel.motionManager.state||{}).currentGroup||'');
  }catch(e){}
  try{
    var info=window.__stateTogglesInfo?window.__stateTogglesInfo():[];
    var t=info.filter(function(x){return x.id==='touch_drag25';})[0];
    o.on=t?t.on:null; o.tw=t?t.tw:null;
  }catch(e){}
  try{var p=document.getElementById('l2Hit');o.pill=p?p.textContent:null;}catch(e){}
  return JSON.stringify(o);
})()"""

SCREENOF = r"""(function(){
  var s=window.__L2_SCREENOF?window.__L2_SCREENOF('TouchDrag25'):null;
  if(!s||s.cx===undefined) return JSON.stringify({err:'NO_GEOM'});
  var hit=window.__L2_LOCALHIT?window.__L2_LOCALHIT(s.cx,s.cy):null;
  return JSON.stringify({at:[s.cx,s.cy], n:s.n, hit:hit});
})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='p0v2')
try:
    time.sleep(22)
    print('切 tab:', pg.ev(CUT))
    time.sleep(14)

    # 进 idle1（最多 5 次，确认 group）
    g = ''
    for t in range(5):
        pg.ev(PLAY_IDLE1)
        time.sleep(1.5)
        g = pg.ev(GROUP)
        print('  进 idle1 尝试%d -> group=%s' % (t + 1, g))
        if g == 'idle1':
            break
    if g != 'idle1':
        print('❌ 无法进入 idle1，终止')
    else:
        time.sleep(1)
        print('\n=== 点击前 ===')
        print(' ', pg.ev(TRIPLE))
        geo = pg.ev(SCREENOF)
        print(' 几何:', geo)
        if isinstance(geo, str):
            try:
                geo = json.loads(geo)
            except Exception:
                geo = {}
        if geo.get('err') or geo.get('hit') != 'TouchDrag25':
            print('❌ TouchDrag25 几何不可用:', geo)
        else:
            sx, sy = geo['at']
            print('\n=== CDP 真实点击 (%d,%d) ===' % (sx, sy))
            pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseMoved', 'x': sx, 'y': sy})
            pg.cmd('Input.dispatchMouseEvent', {'type': 'mousePressed', 'x': sx, 'y': sy,
                                                'button': 'left', 'clickCount': 1})
            time.sleep(0.08)
            pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseReleased', 'x': sx, 'y': sy,
                                                'button': 'left', 'clickCount': 1})
            print('\n帧采样（cell.val/prio | core | on | pill）:')
            for k in range(8):
                time.sleep(0.18)
                r = pg.ev(TRIPLE)
                if isinstance(r, str):
                    try:
                        r = json.loads(r)
                    except Exception:
                        r = {}
                c = r.get('cell') or {}
                print('  f%d: cell=%s/%s  core=%s  on=%s  pill=%s'
                      % (k, c.get('val'), c.get('prio'), r.get('core'),
                         r.get('on'), (r.get('pill') or '')[:26]))
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass
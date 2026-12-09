"""复现审核员的 P0 指控：修复是否真的生效。

## 审核员的观察（t1 reject）
```
__l2ExecDump 的 touch_drag25 cell（点击前）      {"val":0,"prio":30,"blend":0}
CDP 点击 TouchDrag25 后 6 帧采样               core25 恒 0，cell25 恒 {val:0,prio:30}
```
⇒ 什么都没写进去，而 verify_2324_single.py 却读到 core=1。

## 本脚本（按审核员建议的判据）
① 同帧读 `cell.val` 与 `core`，要求 `cell.val===_on && core===_on`
② 先证真通：`__stateTogglesInfo()` 的 `on` 翻转 + pill 文本变化
③ 用 CDP `Input.dispatchMouseEvent` 走真实 pointer 入口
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
       'for(var i=0;i<tl.children.length;i++){var c=tl.children[i];'
       'if(c.dataset&&c.dataset.k==="live2d"){'
       'if(!c.classList.contains("on"))c.click();return "OK";}}return "NO";})()')

# 一次调用内：cell + core + _on + pill 全读（同帧）
TRIPLE = r"""(function(){
  var o={};
  /* cell（paramExec 的 lastSnap） */
  try{
    var d=window.__l2ExecDump&&window.__l2ExecDump();
    var c=d&&d['touch_drag25'];
    o.cell = c?{val:c.val, prio:c.prio}:null;
  }catch(e){ o.cellErr=String(e).slice(0,50); }
  /* core */
  try{
    var m=window.__l2ModelRef&&window.__l2ModelRef();
    var cm=m.internalModel.coreModel;
    var i=cm.getParameterIndex('touch_drag25');
    o.core = i>=0?+cm.getParameterValueByIndex(i).toFixed(4):null;
  }catch(e){ o.coreErr=String(e).slice(0,50); }
  /* STOGS _on */
  try{
    var info=window.__stateTogglesInfo?window.__stateTogglesInfo():[];
    var t=info.filter(function(x){return x.id==='touch_drag25';})[0];
    o.on = t?t.on:null;
    o.hasTw = t?t.tw:null;
  }catch(e){}
  /* pill */
  try{ var p=document.getElementById('l2Hit'); o.pill=p?p.textContent:null; }catch(e){}
  /* 当前组 */
  try{
    var mm=window.__l2ModelRef().internalModel.motionManager;
    o.group=String((mm.state||{}).currentGroup||'');
  }catch(e){}
  return JSON.stringify(o);
})()"""

SCREENOF = r"""(function(){
  var s=window.__L2_SCREENOF?window.__L2_SCREENOF('TouchDrag25'):null;
  if(!s||s.cx===undefined) return JSON.stringify({err:'NO_GEOM'});
  var hit=window.__L2_LOCALHIT?window.__L2_LOCALHIT(s.cx,s.cy):null;
  return JSON.stringify({at:[s.cx,s.cy], n:s.n, hit:hit});
})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='p0repro')
try:
    time.sleep(24)
    print('切 tab:', pg.ev(CUT))
    time.sleep(16)

    # ═══ 先进 idle1（否则 TouchDrag25 无几何，group 停在 idle）═══
    for _t in range(5):
        pg.ev("(function(){try{window.__l2play('idle1')}catch(e){};return 1})()")
        time.sleep(1.5)
        g0 = pg.ev('(function(){try{var m=window.__l2ModelRef();'
                   'return m?String(m.internalModel.motionManager.state.currentGroup||''):''}'
                   'catch(e){return ''}})()')
        print('  尝试进 idle1 ->', g0)
        if g0 == 'idle1': break
    time.sleep(1)

    print('\n=== 点击前 ===')
    print(' ', pg.ev(TRIPLE))
    g = pg.ev(SCREENOF)
    print(' 几何:', g)

    if isinstance(g, str):
        try:
            g = json.loads(g)
        except Exception:
            g = {}
    if g.get('err') or g.get('hit') != 'TouchDrag25':
        print('\n❌ 无法定位 TouchDrag25，终止')
    else:
        sx, sy = g['at']
        print(f'\n=== CDP 真实点击 ({sx},{sy}) ===')
        pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseMoved', 'x': sx, 'y': sy})
        pg.cmd('Input.dispatchMouseEvent', {'type': 'mousePressed', 'x': sx, 'y': sy,
                                            'button': 'left', 'clickCount': 1})
        time.sleep(0.08)
        pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseReleased', 'x': sx, 'y': sy,
                                            'button': 'left', 'clickCount': 1})
        # 逐帧采样 8 帧
        print('\n 帧采样（cell.val / cell.prio / core / on / pill）:')
        for k in range(8):
            time.sleep(0.18)
            r = pg.ev(TRIPLE)
            if isinstance(r, str):
                try:
                    r = json.loads(r)
                except Exception:
                    r = {}
            c = r.get('cell') or {}
            print('  f%d: cell=%s core=%s on=%s pill=%s'
                  % (k, c, r.get('core'), r.get('on'),
                     (r.get('pill') or '')[:28]))
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass
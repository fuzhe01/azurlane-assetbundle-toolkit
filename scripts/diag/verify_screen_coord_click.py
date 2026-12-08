"""用正确的坐标系（屏幕坐标 + __L2_LOCALHITALL）定位并点击 TouchDrag6/7/8。

## 坐标系澄清（本轮查清）
```
__L2_HIT      吃 V 空间（模型坐标，量级 ±40）      ← 我之前误用
__L2_LOCALHIT 吃屏幕坐标（内部 P2V 转换）           ← 正确
```

## 方法
① 播 idle21（16ms 内生效，用 rAF 高频采样确认）
② 动画播放中，用 __L2_LOCALHITALL 在画布网格上扫描屏幕坐标
③ 找到 TouchDrag6 的真实屏幕位置后点击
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

# 页面内一体化：播 + 延时扫描（用屏幕坐标）+ 返回
RUN = r"""(function(delayMs){
  var m=window.__l2ModelRef&&window.__l2ModelRef();
  if(!m) return 'NO_MODEL';
  var mm=m.internalModel.motionManager;
  window.__r3={log:[]};
  try{ window.__l2play('idle21'); }catch(e){ window.__r3.err='play'; return 'ERR'; }
  setTimeout(function(){
    window.__r3.groupAtScan=(mm.state||{}).currentGroup;
    var wrap=document.getElementById('l2wrap');
    if(!wrap){ window.__r3.err='NO_WRAP'; return; }
    var r=wrap.getBoundingClientRect();
    var f=window.__L2_LOCALHITALL;   /* ★ 屏幕坐标 */
    if(typeof f!=='function'){ window.__r3.err='NO_FN'; return; }
    var want=['TouchDrag6','TouchDrag7','TouchDrag8'];
    var found={};
    var NX=140, NY=100;
    for(var iy=0;iy<=NY;iy++){
      for(var ix=0;ix<=NX;ix++){
        var cx=r.left+r.width*ix/NX, cy=r.top+r.height*iy/NY;
        var h=null; try{ h=f(cx,cy); }catch(e){ continue; }
        if(!h||!h.length) continue;
        for(var k=0;k<h.length;k++){
          var nm=h[k];
          if(want.indexOf(nm)<0) continue;
          if(!found[nm]) found[nm]={n:0,minx:1e9,maxx:-1e9,miny:1e9,maxy:-1e9};
          var v=found[nm]; v.n++;
          if(cx<v.minx)v.minx=cx; if(cx>v.maxx)v.maxx=cx;
          if(cy<v.miny)v.miny=cy; if(cy>v.maxy)v.maxy=cy;
        }
      }
    }
    var out={};
    Object.keys(found).forEach(function(k){
      var v=found[k];
      out[k]={n:v.n, sx:Math.round((v.minx+v.maxx)/2), sy:Math.round((v.miny+v.maxy)/2)};
    });
    window.__r3.zones=out;
    window.__r3.done=1;
  }, delayMs);
  return 'STARTED';
})(__DELAY__)"""

READ = r"""(function(){
  var o=window.__r3||{};
  var m=window.__l2ModelRef&&window.__l2ModelRef();
  var mm=m&&m.internalModel&&m.internalModel.motionManager;
  var cm=m&&m.internalModel&&m.internalModel.coreModel;
  var g=function(n){try{var i=cm.getParameterIndex(n);return i>=0?+cm.getParameterValueByIndex(i).toFixed(2):null;}catch(e){return null;}};
  o.now={group:(mm&&mm.state||{}).currentGroup,p162:g('Param162'),p163:g('Param163'),p164:g('Param164')};
  return JSON.stringify(o);})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='screencoord')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(9)
    print('启动:', pg.ev(RUN.replace('__DELAY__', '300')))
    for _ in range(25):
        time.sleep(0.4)
        r = pg.ev(READ)
        if isinstance(r, str):
            try:
                r = json.loads(r)
            except Exception:
                continue
        if r.get('done'):
            print('扫描时 group:', r.get('groupAtScan'))
            print('判定区（屏幕坐标）:', json.dumps(r.get('zones'), ensure_ascii=False))
            print('当前:', json.dumps(r.get('now'), ensure_ascii=False))
            z = r.get('zones') or {}
            if 'TouchDrag6' in z:
                sx, sy = z['TouchDrag6']['sx'], z['TouchDrag6']['sy']
                print(f"\n真实点击 TouchDrag6 @ ({sx},{sy})")
                pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseMoved', 'x': sx, 'y': sy})
                pg.cmd('Input.dispatchMouseEvent', {'type': 'mousePressed', 'x': sx, 'y': sy,
                                                    'button': 'left', 'clickCount': 1})
                time.sleep(0.08)
                pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseReleased', 'x': sx, 'y': sy,
                                                    'button': 'left', 'clickCount': 1})
                for t in range(8):
                    time.sleep(0.4)
                    rr = pg.ev(READ)
                    if isinstance(rr, str):
                        try:
                            rr = json.loads(rr)
                        except Exception:
                            continue
                    print(f'  +{(t+1)*0.4:.1f}s:', json.dumps(rr.get('now'), ensure_ascii=False))
            break
    else:
        print('超时')
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass
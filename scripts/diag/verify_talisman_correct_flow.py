"""正确流程：播 idle21 → 动画期间定位 touch_drag6/7/8 → 真实点击 → 观察符纸。

## 关键修正（前几轮的错误）
- `play('idle21')` **是生效的**（16ms 内切组），之前等 2 秒读到 idle 是因为已回落
- 判定区随动画移动 ⇒ 必须**在动画播放期间**定位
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

# 一体化：播 idle21 → 等 N ms → 扫描 → 返回结果（全在页面内，无 CDP 往返）
RUN = r"""(function(delayMs){
  var m=window.__l2ModelRef&&window.__l2ModelRef();
  if(!m) return 'NO_MODEL';
  var mm=m.internalModel.motionManager, cm=m.internalModel.coreModel;
  window.__runResult={stage:'start', samples:[]};
  try{ window.__l2play('idle21'); }catch(e){ window.__runResult.err='play:'+e; return 'ERR'; }
  setTimeout(function(){
    window.__runResult.stage='scan';
    window.__runResult.group=(mm.state||{}).currentGroup;
    var cv=document.querySelector('#l2wrap canvas');
    if(!cv){ window.__runResult.err='NO_CANVAS'; return; }
    var cr=cv.getBoundingClientRect(), W=cv.width, H=cv.height;
    var f=window.__L2_HIT;
    var want=['TouchDrag6','TouchDrag7','TouchDrag8'];
    var found={};
    for(var iy=0;iy<=240;iy++){
      for(var ix=0;ix<=360;ix++){
        var lx=W*ix/360, ly=H*iy/240;
        var h=null; try{ h=f(lx,ly); }catch(e){ continue; }
        if(!h) continue;
        var nm=(typeof h==='string')?h:(h.name||h.id);
        if(!nm || want.indexOf(nm)<0) continue;
        if(!found[nm]) found[nm]={n:0,minx:1e9,maxx:-1e9,miny:1e9,maxy:-1e9};
        var v=found[nm]; v.n++;
        if(lx<v.minx)v.minx=lx; if(lx>v.maxx)v.maxx=lx;
        if(ly<v.miny)v.miny=ly; if(ly>v.maxy)v.maxy=ly;
      }
    }
    var out={};
    Object.keys(found).forEach(function(k){
      var v=found[k];
      var lx=(v.minx+v.maxx)/2, ly=(v.miny+v.maxy)/2;
      out[k]={n:v.n, sx:Math.round(cr.left+lx/W*cr.width), sy:Math.round(cr.top+ly/H*cr.height)};
    });
    window.__runResult.zones=out;
    window.__runResult.stage='done';
  }, delayMs);
  return 'STARTED';
})(__DELAY__)"""

READ = r"""(function(){
  var o=window.__runResult||{};
  var m=window.__l2ModelRef&&window.__l2ModelRef();
  var mm=m&&m.internalModel&&m.internalModel.motionManager;
  var cm=m&&m.internalModel&&m.internalModel.coreModel;
  var g=function(n){try{var i=cm.getParameterIndex(n);return i>=0?+cm.getParameterValueByIndex(i).toFixed(2):null;}catch(e){return null;}};
  o.now={group:(mm&&mm.state||{}).currentGroup,
         p162:g('Param162'),p163:g('Param163'),p164:g('Param164')};
  return JSON.stringify(o);})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='idle21scan')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(9)
    # 在 idle21 播放 300ms 后扫描（动画已进入符纸段）
    print('启动:', pg.ev(RUN.replace('__DELAY__', '300')))
    for _ in range(20):
        time.sleep(0.4)
        r = pg.ev(READ)
        if isinstance(r, str):
            try:
                r = json.loads(r)
            except Exception:
                continue
        if r.get('stage') == 'done':
            print('\n扫描完成，group=', r.get('group'))
            print('判定区:', json.dumps(r.get('zones'), ensure_ascii=False))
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
                for t in range(6):
                    time.sleep(0.5)
                    rr = pg.ev(READ)
                    if isinstance(rr, str):
                        try:
                            rr = json.loads(rr)
                        except Exception:
                            continue
                    print(f'  +{(t+1)*0.5:.1f}s:', json.dumps(rr.get('now'), ensure_ascii=False))
            break
    else:
        print('超时')
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass
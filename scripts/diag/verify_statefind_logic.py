"""关键验证：在页面里直接调 stateFind 的等价逻辑，确认能否命中。

## 已知
- STOGS 有 6 条，含 {trigger:'touchdrag25', id:'touch_drag25'}  ✅ 实测
- normHit('TouchDrag25') = 'touchdrag25'                        ✅ 实测
- 但 onUp 里的 `const _st0 = stateFind(name)` 似乎返回 null

## 本脚本
用 __stateTogglesInfo() 拿到的数据自己跑一遍 find，确认逻辑上能命中；
再检查 onUp 里 L18178 那一刻的 name 是什么（可能不是 'TouchDrag25'）。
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

RUN = r"""(function(){
  var m=window.__l2ModelRef&&window.__l2ModelRef();
  var cm=m.internalModel.coreModel;
  var wrap=document.getElementById('l2wrap');
  var r=wrap.getBoundingClientRect();
  window.__v25={log:[]};
  /* ① 逻辑验证：用 info 数据自己 find */
  try{
    var info=window.__stateTogglesInfo?window.__stateTogglesInfo():[];
    var nh=window.L2DUtil.normHit;
    var h=nh('TouchDrag25');
    var hit=(info||[]).find(function(t){ return t.trigger===h; });
    window.__v25.logic={norm:h, found:!!hit, hit:hit||null, total:info.length};
  }catch(e){ window.__v25.logicErr=String(e).slice(0,100); }
  /* ② 关键：localHit 在这个点返回什么 name */
  var f=window.__L2_LOCALHIT;
  var fall=window.__L2_LOCALHITALL;
  var pt=null;
  for(var iy=0;iy<=200 && !pt;iy++) for(var ix=0;ix<=300;ix++){
    var cx=r.left+r.width*ix/300, cy=r.top+r.height*iy/200;
    var h2=null; try{ h2=fall(cx,cy); }catch(e){ continue; }
    if(h2&&h2.length&&h2.indexOf('TouchDrag25')>=0){ pt={x:cx,y:cy}; break; }
  }
  window.__v25.at=pt?[Math.round(pt.x),Math.round(pt.y)]:null;
  if(pt){
    try{ window.__v25.localHit=f(pt.x,pt.y); }catch(e){ window.__v25.localHitErr=String(e).slice(0,80); }
    try{ window.__v25.hitAll=fall(pt.x,pt.y); }catch(e){}
  }
  window.__v25.done=1;
  return 'DONE';
})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='v25logic')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(10)
    pg.ev("(function(){try{window.__l2play('idle1')}catch(e){};return 1})()")
    time.sleep(2)
    print(pg.ev(RUN))
    time.sleep(1)
    r = pg.ev("(function(){return JSON.stringify(window.__v25||{})})()")
    if isinstance(r, str):
        try:
            r = json.loads(r)
        except Exception:
            r = {}
    print(json.dumps(r, ensure_ascii=False, indent=1)[:1800])
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass
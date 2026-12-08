"""验证审核提出的根因：hitAt 的「最大下标者胜」抢走了 TouchDrag25。

## 审核的判据（l2d_hittest.js:180-187）
```js
const _dp = dpIndexOf();
for (const c of cands) {
  const p = _dp[String(c.name).toLowerCase()];
  if (p === undefined) continue;
  if (p > bestP) { bestP = p; best = c; }
}
return best ? best.name : null;
```
dpIndexOf 只按 r.draw 注册，不看 kind；下标严格递增。

## 本脚本验证
① TouchDrag25 的几何包围盒
② 相邻区（24/26/27）的几何包围盒，看是否重叠
③ 在 TouchDrag25 的中心点，hitAll 返回哪些区、dp 下标各是多少
④ 阴性对照：TouchDrag23/24（同 kind）能否命中并生效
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

DIAG = r"""(function(){
  var m=window.__l2ModelRef&&window.__l2ModelRef();
  if(!m) return JSON.stringify({err:'NO_MODEL'});
  var cm=m.internalModel.coreModel;
  var wrap=document.getElementById('l2wrap');
  var r=wrap.getBoundingClientRect();
  var o={zones:{}, dp:{}};
  /* ① 各区的 Cubism bbox */
  ['TouchDrag23','TouchDrag24','TouchDrag25','TouchDrag26','TouchDrag27',
   'TouchDrag30','TouchDrag31','TouchDrag32','TouchDrag33'].forEach(function(nm){
    var di=-1; try{ di=cm.getDrawableIndex(nm); }catch(e){}
    if(di<0){ o.zones[nm]='NO_DRAW'; return; }
    var vs=cm.getDrawableVertexPositions(di);
    if(!vs||vs.length<8){ o.zones[nm]='NO_VERT'; return; }
    var xs=[],ys=[];
    for(var k=0;k<vs.length;k+=2){ xs.push(vs[k]); ys.push(vs[k+1]); }
    o.zones[nm]={
      vis:(function(){try{return cm.getDrawableDynamicFlagIsVisible(di)}catch(e){return null}})(),
      bbox:[+Math.min.apply(null,xs).toFixed(1),+Math.min.apply(null,ys).toFixed(1),
            +Math.max.apply(null,xs).toFixed(1),+Math.max.apply(null,ys).toFixed(1)]
    };
  });
  /* ② dpIndexOf（页面出口？） */
  var exp=Object.keys(window).filter(function(k){return /dpIndex|DPINDEX/i.test(k);});
  o.dpExport=exp;
  try{
    var f=window.__l2DpIndex;
    if(typeof f==='function') o.dp=f();
  }catch(e){}
  /* ③ 在 TouchDrag25 中心点，hitAll 返回什么 */
  var fall=window.__L2_LOCALHITALL;
  var loc=window.__L2_LOCALHIT;
  var found=null;
  for(var iy=0;iy<=200 && !found;iy++) for(var ix=0;ix<=300;ix++){
    var cx=r.left+r.width*ix/300, cy=r.top+r.height*iy/200;
    var h=null; try{ h=fall(cx,cy); }catch(e){ continue; }
    if(h&&h.length&&h.indexOf('TouchDrag25')>=0){ found={x:cx,y:cy,h:h.slice()}; break; }
  }
  o.at25=found?{screen:[Math.round(found.x),Math.round(found.y)], hitAll:found.h}:null;
  if(found){
    try{ o.single=loc(found.x,found.y); }catch(e){ o.singleErr=String(e).slice(0,80); }
  }
  return JSON.stringify(o, null, 1);})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='hitgrab')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(10)
    pg.ev("(function(){try{window.__l2play('idle1')}catch(e){};return 1})()")
    time.sleep(2)
    r = pg.ev(DIAG)
    if isinstance(r, str):
        try:
            r = json.loads(r)
        except Exception:
            r = {}
    print('=== 各区几何 ===')
    for nm, v in (r.get('zones') or {}).items():
        print(f'  {nm:14s} {v}')
    print()
    print('=== TouchDrag25 的命中点 ===')
    print(' ', json.dumps(r.get('at25'), ensure_ascii=False))
    print('  单点裁决 localHit =', r.get('single'))
    print()
    print('dpIndex 出口:', r.get('dpExport'))
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass
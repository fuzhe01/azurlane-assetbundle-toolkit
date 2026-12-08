"""在 idle21 状态下扫描：哪个参数能把 TouchDrag7/8 移回画布内。

## 关键发现（scan_driver_param.py）
```
默认（未播动画）：TouchDrag6/7/8 三者**完全同位** [19.5, 980.8, 33, 988.8]
播 idle21 后：  TouchDrag7 → [-58.2,-526.6,...]（移出画布）
                TouchDrag8 → [-24.6,-586.1,...]
⇒ idle21 把 7/8 移出去（表示"尚未出现"）
⇒ 用户描述「点击6出现7并覆盖6」⇔ 某个动作/参数把 7 移回来
```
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

SCAN = r"""(function(){
  var m=window.__l2ModelRef&&window.__l2ModelRef();
  if(!m) return JSON.stringify({err:'NO_MODEL'});
  var cm=m.internalModel.coreModel;
  var n=cm.getParameterCount?cm.getParameterCount():0;
  var ids=[];
  for(var i=0;i<n;i++){ try{ ids.push(String(cm.getParameterId(i))); }catch(e){} }
  function bbox(nm){
    var di=-1; try{ di=cm.getDrawableIndex(nm); }catch(e){ return null; }
    if(di<0) return null;
    var vs=cm.getDrawableVertexPositions(di);
    if(!vs||vs.length<8) return null;
    var xs=[],ys=[];
    for(var k=0;k<vs.length;k+=2){ xs.push(vs[k]); ys.push(vs[k+1]); }
    return [Math.min.apply(null,xs),Math.min.apply(null,ys),
            Math.max.apply(null,xs),Math.max.apply(null,ys)];
  }
  function setP(nm,v){
    try{
      var i=cm.getParameterIndex(nm);
      if(i<0) return false;
      cm._parameterValues[i]=v;
      if(cm._savedParameters) cm._savedParameters[i]=v;
      return true;
    }catch(e){ return false; }
  }
  var base7=bbox('TouchDrag7'), base8=bbox('TouchDrag8');
  var hits=[];
  for(var pi=0;pi<ids.length;pi++){
    var pid=ids[pi];
    if(/^(ParamAngle|ParamEye|ParamMouth|ParamBrow|ParamBody|ParamBreath|ParamHair)/.test(pid)) continue;
    for(var vi=0;vi<3;vi++){
      var v=[0,1,10][vi];
      if(!setP(pid,v)) continue;
      try{ cm.update(); }catch(e){}
      var b7=bbox('TouchDrag7'), b8=bbox('TouchDrag8');
      var ch7=(b7&&base7)?Math.abs(b7[0]-base7[0])+Math.abs(b7[1]-base7[1]):0;
      var ch8=(b8&&base8)?Math.abs(b8[0]-base8[0])+Math.abs(b8[1]-base8[1]):0;
      if(ch7>1||ch8>1){
        hits.push({p:pid, v:v, d7:+ch7.toFixed(0), d8:+ch8.toFixed(0),
                   b7:b7?b7.map(function(x){return +x.toFixed(1)}):null,
                   b8:b8?b8.map(function(x){return +x.toFixed(1)}):null});
      }
      setP(pid,0);
      try{ cm.update(); }catch(e){}
    }
  }
  return JSON.stringify({params:n,
    base7:base7?base7.map(function(x){return +x.toFixed(1)}):null,
    base8:base8?base8.map(function(x){return +x.toFixed(1)}):null,
    hits:hits});
})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='scanidle')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(10)
    # 先播 idle21，并等它跑一会儿
    pg.ev("(function(){try{window.__l2play('idle21')}catch(e){};return 1})()")
    time.sleep(3.5)
    print('扫描（idle21 状态下）...')
    r = pg.ev(SCAN)
    if isinstance(r, str):
        try:
            r = json.loads(r)
        except Exception:
            r = {'raw': r[:300]}
    print('参数总数:', r.get('params'))
    print('idle21 下 TouchDrag7:', r.get('base7'))
    print('idle21 下 TouchDrag8:', r.get('base8'))
    print()
    hits = r.get('hits') or []
    print(f'能改变 7/8 顶点的参数: {len(hits)} 个')
    for h in hits[:20]:
        print(f"  {h['p']:26s} v={h['v']:>3}  d7={h['d7']:>7} d8={h['d8']:>7}")
        print(f"      b7={h['b7']}  b8={h.get('b8')}")
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass

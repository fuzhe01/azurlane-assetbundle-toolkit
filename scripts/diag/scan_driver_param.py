"""扫描全部参数，找出哪个参数驱动 TouchDrag7/8 的顶点位置。

## 用户澄清（2026-12-09）
> 「判定区6/7/8是逐层出现的，点击6出现7并覆盖6，点击8也是如此覆盖7」
⇒ 三个判定区**物理同位**，逐层覆盖（6 失效 → 7 生效 → 7 失效 → 8 生效）

## 已知矛盾
```
实测：TouchDrag6  bbox=[-2.2,-7.2,3.1,7.3]   在画布内
     TouchDrag7  bbox=[-58.2,-526.6,...]    y=-526（画布外）
     TouchDrag8  bbox=[-24.6,-586.1,...]    y=-586（画布外）
     Param162/163/164 全设 1 ⇒ 顶点不动
⇒ 驱动它们的**不是** Param162/163/164
```

## 本脚本
对模型的所有参数逐个扫值（0/1/-1/10），看哪个能让 TouchDrag7/8 的 bbox 移进画布。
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
      if(i<0) return;
      cm._parameterValues[i]=v;
      if(cm._savedParameters) cm._savedParameters[i]=v;
    }catch(e){}
  }
  function inCanvas(b){
    if(!b) return false;
    /* 画布 Cubism 尺寸约 ±10（实测 cux=33.93/2=17, cuy=20/2=10） */
    return Math.abs(b[0])<40 && Math.abs(b[1])<40 && Math.abs(b[2])<40 && Math.abs(b[3])<40;
  }
  var base7=bbox('TouchDrag7'), base8=bbox('TouchDrag8');
  var hits=[];
  /* 逐个参数试探 */
  for(var pi=0;pi<ids.length;pi++){
    var pid=ids[pi];
    if(/^(ParamAngle|ParamEye|ParamMouth|ParamBrow|ParamBody|ParamBreath|ParamHair)/.test(pid)) continue;
    for(var vi=0;vi<4;vi++){
      var v=[0,1,-1,10][vi];
      setP(pid,v);
      try{ cm.update(); }catch(e){}
      var b7=bbox('TouchDrag7'), b8=bbox('TouchDrag8');
      var ch7=(b7&&base7)?Math.abs(b7[0]-base7[0])+Math.abs(b7[1]-base7[1]):0;
      var ch8=(b8&&base8)?Math.abs(b8[0]-base8[0])+Math.abs(b8[1]-base8[1]):0;
      if(ch7>1||ch8>1){
        hits.push({p:pid, v:v, d7:+ch7.toFixed(1), d8:+ch8.toFixed(1),
                   in7:inCanvas(b7), in8:inCanvas(b8),
                   b7:b7?b7.map(function(x){return +x.toFixed(1)}):null,
                   b8:b8?b8.map(function(x){return +x.toFixed(1)}):null});
      }
      setP(pid,0);
      try{ cm.update(); }catch(e){}
    }
  }
  return JSON.stringify({params:n, base7:base7?base7.map(function(x){return +x.toFixed(1)}):null,
    base8:base8?base8.map(function(x){return +x.toFixed(1)}):null,
    hits:hits.slice(0,40)});
})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='paramscan')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(10)
    print('扫描中（可能需要 30-60 秒）...')
    r = pg.ev(SCAN)
    if isinstance(r, str):
        try:
            r = json.loads(r)
        except Exception:
            r = {'raw': r[:400]}
    print('参数总数:', r.get('params'))
    print('TouchDrag7 基准:', r.get('base7'))
    print('TouchDrag8 基准:', r.get('base8'))
    print()
    hits = r.get('hits') or []
    print(f'能改变 7/8 顶点的参数: {len(hits)} 个试探命中')
    for h in hits[:25]:
        print(f"  {h['p']:26s} v={h['v']:>3}  d7={h['d7']:>8} d8={h['d8']:>8}  "
              f"in7={h['in7']} in8={h['in8']}")
        if h.get('b7'):
            print(f"      b7={h['b7']} b8={h.get('b8')}")
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass

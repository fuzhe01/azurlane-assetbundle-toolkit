"""查 TouchDrag23/24 判定区的真实几何：顶点、画布映射、是否在可视区。

## 背景（审核 P2-1）
`__L2_LOCALHIT` 60×60 网格扫描 TouchDrag23 命中 0 点；顶点 y=-27710（画布高 805）。
要判：这是「判定区本来就在画布外」还是「我们的坐标换算错了」。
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

# 查 drawable 的顶点（Cubism 原生坐标）与可见性
GEO = r"""(function(){
  var m=window.__l2ModelRef&&window.__l2ModelRef();
  if(!m) return JSON.stringify({err:'NO_MODEL'});
  var im=m.internalModel, cm=im.coreModel;
  var o={};
  o.imSize=[im.width, im.height];
  o.ppu=im.pixelsPerUnit;
  var names=['TouchDrag23','TouchDrag24','TouchDrag6','TouchDrag7','TouchDrag8',
             'TouchDrag16','TouchDrag25','TouchDrag26','TouchDrag27'];
  o.draws={};
  for(var i=0;i<names.length;i++){
    var nm=names[i];
    var di=-1;
    try{ di=cm.getDrawableIndex(nm); }catch(e){}
    if(di<0){ o.draws[nm]='NO_DRAWABLE'; continue; }
    var rec={idx:di};
    try{ rec.vis=cm.getDrawableDynamicFlagIsVisible(di); }catch(e){}
    try{ rec.op=+cm.getDrawableOpacity(di).toFixed(3); }catch(e){}
    try{ rec.vertN=cm.getDrawableVertexCount(di); }catch(e){}
    // 顶点位置（Cubism 原生坐标，中心原点 y 向上）
    try{
      var vs=cm.getDrawableVertexPositions(di);
      if(vs && vs.length>=2){
        var xs=[], ys=[];
        for(var k=0;k<vs.length;k+=2){ xs.push(vs[k]); ys.push(vs[k+1]); }
        rec.bboxV=[Math.min.apply(null,xs).toFixed(1), Math.min.apply(null,ys).toFixed(1),
                   Math.max.apply(null,xs).toFixed(1), Math.max.apply(null,ys).toFixed(1)];
        rec.cxV=((Math.min.apply(null,xs)+Math.max.apply(null,xs))/2).toFixed(1);
        rec.cyV=((Math.min.apply(null,ys)+Math.max.apply(null,ys))/2).toFixed(1);
      }
    }catch(e){ rec.vertErr=String(e).slice(0,60); }
    o.draws[nm]=rec;
  }
  return JSON.stringify(o);})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='geo')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(10)
    r = pg.ev(GEO)
    if isinstance(r, str):
        try:
            r = json.loads(r)
        except Exception:
            pass
    print('internalModel 尺寸:', r.get('imSize'), 'ppu:', r.get('ppu'))
    print()
    for nm, rec in (r.get('draws') or {}).items():
        if rec == 'NO_DRAWABLE':
            print(f'  {nm:14s} NO_DRAWABLE')
            continue
        print(f"  {nm:14s} idx={rec.get('idx')} vis={rec.get('vis')} op={rec.get('op')} "
              f"vertN={rec.get('vertN')}")
        if rec.get('bboxV'):
            print(f"                 bbox(V)={rec['bboxV']}  center=({rec.get('cxV')},{rec.get('cyV')})")
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass
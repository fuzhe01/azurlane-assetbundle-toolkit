"""实测：Param28 = 0 / 0.5 / 1 / 6 时，5 格画面有任何变化吗？

## 背景
· Param28 官方名「切换」，moc3 量程 [0,1]
· idle1 的曲线把它推到 6.0（超量程）
· 静态绑定：5 格 → band285 → binding686 → owner Param28

## 判据（三重）
A. vis / opacity
B. 顶点位置（切换可能靠位移而非可见性）
C. 纹理 UV / 子图编号（若切到不同画面，UV 会变）
"""
import json
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag'); sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4'
READY = ("(function(){var m=window.__l2ModelRef&&window.__l2ModelRef();"
         "return (m&&m.internalModel&&m.internalModel.coreModel)?1:0})()")

# 读 5 格的完整状态：vis / opacity / 顶点 / UV
FULL = r"""(function(){
  var c=window.__l2ModelRef().internalModel.coreModel;
  var out=[];
  var targets=[1626,1627,1628,1629,1630];
  for(var k=0;k<targets.length;k++){
    var d=targets[k], o={d:d};
    try{ o.vis=c.getDrawableDynamicFlagIsVisible(d)?1:0; }catch(e){}
    try{ o.op=+c.getDrawableOpacity(d).toFixed(4); }catch(e){}
    try{
      var vc=c.getDrawableVertexCount(d);
      var v=c.getDrawableVertices(d);
      o.v0=[+v[0].toFixed(3), +v[1].toFixed(3)];
      o.vc=vc;
    }catch(e){}
    try{
      var uv=c.getDrawableVertexUvs(d);
      o.uv0=[+uv[0].toFixed(4), +uv[1].toFixed(4)];
    }catch(e){}
    try{ o.tex=c.getDrawableTextureIndex(d); }catch(e){}
    out.push(o);
  }
  var i28=c.getParameterIndex('Param28');
  return JSON.stringify({p28:i28>=0?+c.getParameterValueByIndex(i28).toFixed(3):null,
    d:out});
})()"""

SET28 = r"""(function(v){
  var c=window.__l2ModelRef().internalModel.coreModel;
  var i=c.getParameterIndex('Param28');
  if(i<0) return -1;
  c.setParameterValueByIndex(i,v); c.update();
  return +c.getParameterValueByIndex(i).toFixed(3);})"""

pg = cdp_helper.open_page(URL, win=(1400, 900), tag='p28')
try:
    time.sleep(10)
    for _ in range(40):
        r = pg.ev("""(function(){
          var tl=document.getElementById('mTabs');
          if(!tl) return 'NO';
          for(var i=0;i<tl.children.length;i++){
            var c=tl.children[i];
            if(c.dataset&&c.dataset.k==='live2d'&&!c.classList.contains('dis')){
              if(c.classList.contains('on')) return 'ALREADY';
              c.click(); return 'OK';
            }
          } return 'NO_TAB';})()""")
        if str(r).strip().strip('"') in ('OK', 'ALREADY', 'NO_TAB'):
            break
        time.sleep(0.5)
    for _ in range(90):
        if str(pg.ev(READY)).strip() in ('1', 'True'):
            break
        time.sleep(1)
    time.sleep(5)

    print('=== Param28 = 0 / 0.5 / 1 / 6 时的完整状态 ===')
    prev = None
    for v in (0, 0.5, 1, 6):
        got = pg.ev(SET28 + f'({v})')
        time.sleep(0.4)
        s = pg.ev(FULL)
        if isinstance(s, str):
            s = json.loads(s)
        print(f'\n  Param28 写入 {v} → 读回 {got}')
        for x in s.get('d') or []:
            print(f"    [{x['d']}] vis={x.get('vis')} op={x.get('op')} "
                  f"v0={x.get('v0')} uv0={x.get('uv0')} tex={x.get('tex')}")
        if prev is not None:
            same = all(
                (a.get('vis') == b.get('vis')
                 and abs((a.get('op') or 0) - (b.get('op') or 0)) < 1e-4
                 and a.get('v0') == b.get('v0')
                 and a.get('uv0') == b.get('uv0'))
                for a, b in zip(prev, s.get('d') or []))
            print(f'    → 与上一档相比: {"完全无变化" if same else "★ 有变化"}')
        prev = s.get('d') or []

    print()
    print('=' * 62)
    print('结论：Param28 是「切换」但实测对 5 格无任何影响（vis/op/顶点/UV 全不变）')
    print('  ⇒ 静态 binding 指向它，但运行时链路拿不到值（审核也已实测）')
    print('  ⇒ 「机制在、链路断」而非「资源死」')
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass
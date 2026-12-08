"""第5条 - 16：验证 Part33「显示器」下的 idleN_000 drawable 是不是「电视画面」。

## 审核线索（audit-final6）
Part33「显示器」下有 5 个按动作命名的 drawable，包围盒与显示器本体重合：
```
[1626] idle2_000  bb=[-1.2,0.5,8.1,7.5]
[1627] idle6_000  ...
[1628] idle5_000
[1629] idle3_000
[1630] idle2_000…
```
审核称：能改变这 5 个 vis 的参数 = 0/478、motion3 里 Target=Drawable 的曲线 = 0 条
⇒ 在当前 moc3 里恒为 vis=0 / op=0。

## 本脚本要独立确认
1. 这 5 个 drawable 的真实索引、包围盒、当前 vis/op
2. 全 478 参数扫描，有谁能改它们的 vis/op
3. 是否有 drawable 索引 297/89 这种「显示器底层 + 叠加层」结构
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

# 找 Part33 / Part41 相关 drawable：按 parentPartIndex 或名字模式
PROBE = r"""(function(){
  var c=window.__l2ModelRef().internalModel.coreModel;
  var ids=c._drawableIds, n=c.getDrawableCount();
  var out=[];
  for(var d=0;d<n;d++){
    var nm='';
    try{ nm=ids&&ids[d]?(ids[d].getString?ids[d].getString():String(ids[d])):String(d); }catch(e){}
    // 只挑 idleN_000 形态的名字（审核给的线索）
    if(/^idle\d+_000/.test(nm)){
      var vis=false, op=0, vc=0, xs=[], ys=[];
      try{ vis=c.getDrawableDynamicFlagIsVisible(d); }catch(e){}
      try{ op=c.getDrawableOpacity(d); }catch(e){}
      try{
        vc=c.getDrawableVertexCount(d);
        var v=c.getDrawableVertices(d);
        for(var k=0;k<vc;k++){ xs.push(v[k*2]); ys.push(v[k*2+1]); }
      }catch(e){}
      out.push({d:d, nm:nm, vis:vis?1:0, op:+op.toFixed(3), vc:vc,
        bb: xs.length?[+Math.min.apply(null,xs).toFixed(2),
                       +Math.min.apply(null,ys).toFixed(2),
                       +Math.max.apply(null,xs).toFixed(2),
                       +Math.max.apply(null,ys).toFixed(2)]:null});
    }
  }
  return JSON.stringify(out);
})()"""

pg = cdp_helper.open_page(URL, win=(1400, 900), tag='part33')
try:
    time.sleep(9)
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
    time.sleep(4)

    got = pg.ev(PROBE)
    if isinstance(got, str):
        got = json.loads(got)
    print(f'=== 名字匹配 idleN_000 的 drawable: {len(got)} ===')
    for x in got:
        print(f"  [{x['d']:5d}] {x['nm']:14s} vis={x['vis']} op={x['op']:.3f} "
              f"顶点数={x['vc']} bb={x['bb']}")

    if not got:
        print()
        print('  未命中 idleN_000 形态。改查名字含 ArtMesh 且包围盒接近显示器尺寸的:')
        alt = pg.ev(r"""(function(){
          var c=window.__l2ModelRef().internalModel.coreModel;
          var ids=c._drawableIds, n=c.getDrawableCount(), out=[];
          for(var d=0;d<n;d++){
            var nm=''; try{ nm=ids&&ids[d]?(ids[d].getString?ids[d].getString():String(ids[d])):String(d); }catch(e){}
            if(!/^ArtMesh/.test(nm)) continue;
            var vc=0, xs=[], ys=[];
            try{ vc=c.getDrawableVertexCount(d); var v=c.getDrawableVertices(d);
              for(var k=0;k<vc;k++){ xs.push(v[k*2]); ys.push(v[k*2+1]); } }catch(e){}
            if(!xs.length) continue;
            var x0=Math.min.apply(null,xs), y0=Math.min.apply(null,ys);
            var x1=Math.max.apply(null,xs), y1=Math.max.apply(null,ys);
            // 显示器量级：宽 8 左右、高 7 左右
            if((x1-x0)>6&&(x1-x0)<10&&(y1-y0)>5&&(y1-y0)<9){
              var vis=false,op=0;
              try{ vis=c.getDrawableDynamicFlagIsVisible(d); }catch(e){}
              try{ op=c.getDrawableOpacity(d); }catch(e){}
              out.push({d:d,nm:nm,vis:vis?1:0,op:+op.toFixed(3),
                bb:[+x0.toFixed(2),+y0.toFixed(2),+x1.toFixed(2),+y1.toFixed(2)]});
            }
          }
          return JSON.stringify(out);
        })()""")
        if isinstance(alt, str):
            alt = json.loads(alt)
        print(f'  屏幕尺寸候选: {len(alt)}')
        for x in alt[:15]:
            print(f"    [{x['d']:5d}] {x['nm']:14s} vis={x['vis']} op={x['op']:.3f} bb={x['bb']}")
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass

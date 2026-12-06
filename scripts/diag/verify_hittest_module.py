#!/usr/bin/env python3
"""验收：triIn/triArea 抽到 l2d_hittest.js 后与内联实现逐点等价 + 命中判定仍工作。

判据（DoD 6.5，读载荷）：
- M1 window.L2DHit 存在且导出 triIn/triArea（函数存在是前置，不是结论）
- M2 **数值等价**：同一批随机三角形+随机点，模块版与内联旧版结果逐个相同
     （这是拆分的核心判据——「函数存在」证明不了「行为不变」）
- M3 真实命中仍工作：点模型中心能命中某分区；点画布角落命不中
     （阴阳对照：命中/不命中两种结果都要出现，才证明判据有区分力）
"""
import json, os, sys, time
ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4&tab=live2d'

# 等价性：模块版 vs 内联旧实现，随机 500 组
EQUIV = r"""
(function(){
  try{
    var H=window.L2DHit;
    if(!H||typeof H.triIn!=='function'||typeof H.triArea!=='function')
      return JSON.stringify({err:'module missing'});
    // 内联旧实现（与拆分前逐字一致）
    var triInOld=function(x,y,a,b,c){ var d=(b[1]-c[1])*(a[0]-c[0])+(c[0]-b[0])*(a[1]-c[1]);
      if(Math.abs(d)<1e-12) return false;
      var l=((b[1]-c[1])*(x-c[0])+(c[0]-b[0])*(y-c[1]))/d, m=((c[1]-a[1])*(x-c[0])+(a[0]-c[0])*(y-c[1]))/d;
      return l>=-0.02&&m>=-0.02&&(l+m)<=1.04; };
    var triAreaOld=function(a,b,c){ return Math.abs((b[0]-a[0])*(c[1]-a[1])-(c[0]-a[0])*(b[1]-a[1]))/2; };
    var diffIn=0, diffArea=0, hitIn=0, mismatch=[];
    for(var i=0;i<500;i++){
      var a=[Math.random()*10-5,Math.random()*10-5];
      var b=[Math.random()*10-5,Math.random()*10-5];
      var c=[Math.random()*10-5,Math.random()*10-5];
      var x=Math.random()*10-5, y=Math.random()*10-5;
      var r1=H.triIn(x,y,a,b,c), r2=triInOld(x,y,a,b,c);
      if(r1!==r2){ diffIn++; if(mismatch.length<3) mismatch.push({k:'triIn',r1:r1,r2:r2}); }
      if(r1) hitIn++;
      var a1=H.triArea(a,b,c), a2=triAreaOld(a,b,c);
      if(Math.abs(a1-a2)>1e-12){ diffArea++; if(mismatch.length<3) mismatch.push({k:'triArea',a1:a1,a2:a2}); }
    }
    return JSON.stringify({triInDiff:diffIn, triAreaDiff:diffArea, hitCount:hitIn, mismatch:mismatch});
  }catch(e){ return 'ERR:'+e; }
})()
"""

# 真实命中：全画布 40×40 扫描，统计命中点与分区名分布。
# ⚠️ 坐标系：__L2_HIT(x,y) 吃**模型坐标**（内部直接比顶点），
#    __l2LocalHitAll(cx,cy) 才做 屏幕→模型 转换（index.html:16775）。
#    首版误把屏幕坐标喂给 __L2_HIT ⇒ 零命中，是**探针错**不是产品坏。
HIT = r"""
(function(){
  try{
    var w=document.getElementById('l2wrap'); if(!w) return 'no wrap';
    var r=w.getBoundingClientRect();
    var fAll=window.__l2LocalHitAll;
    if(typeof fAll!=='function') return 'no __l2LocalHitAll';
    var hits={}, n=0, total=0;
    for(var iy=1; iy<40; iy++) for(var ix=1; ix<40; ix++){
      var x=r.left+r.width*ix/40, y=r.top+r.height*iy/40;
      total++;
      var arr=fAll(x,y)||[];
      if(arr.length){ n++; arr.forEach(function(o){ if(o&&o.name) hits[o.name]=(hits[o.name]||0)+1; }); }
    }
    return JSON.stringify({sampled:total, hitPoints:n, zones:hits});
  }catch(e){ return 'ERR:'+e; }
})()
"""


def main():
    pg = cdp_helper.open_page(URL, win=(1400, 900), tag='hittest')
    ok = True
    try:
        # 等被测出口真就绪（技能 §7.3：等被测对象，不等上游）
        ready = False
        for _ in range(90):
            v = pg.ev("(function(){var m=window.__l2ModelRef&&window.__l2ModelRef();"
                      "var g=(m&&(m.internalModel.motionManager.state||{}).currentGroup)||'';"
                      "return (g&&typeof window.__L2_HIT==='function'&&!!window.L2DHit)?1:0})()")
            if str(v).strip() in ('1', 'True'):
                ready = True
                break
            time.sleep(1)
        print('就绪(模型+__L2_HIT+L2DHit):', ready)
        if not ready:
            return 1

        r = pg.ev(EQUIV)
        print('M2 等价性:', r)
        try:
            d = json.loads(r)
            if d.get('err'):
                ok = False
            else:
                if d['triInDiff'] != 0 or d['triAreaDiff'] != 0:
                    ok = False
                    print('  [FAIL] 模块版与内联版数值不一致')
                else:
                    print(f'  [PASS] 500 组随机三角形零差异（其中 {d["hitCount"]} 组命中，说明采样有效）')
                    if d['hitCount'] == 0:
                        ok = False
                        print('  [FAIL] 采样里没有任何命中 ⇒ 等价性无区分力')
        except Exception as e:
            ok = False; print('  解析失败', e)

        time.sleep(1)
        h = pg.ev(HIT)
        print('M3 全画布扫描:', h)
        try:
            d = json.loads(h)
            n, zones = d.get('hitPoints', 0), d.get('zones') or {}
            if n > 0 and len(zones) > 0:
                top = sorted(zones.items(), key=lambda kv: -kv[1])[:4]
                print(f'  [PASS] {d["sampled"]} 点采样命中 {n} 点，覆盖 {len(zones)} 个分区；'
                      f'Top: {top}')
                # 阴阳：命中区数应远小于总采样（不是全命中）
                if n >= d.get('sampled', 1):
                    ok = False; print('  [FAIL] 全点命中 ⇒ 判据无区分力（几何退化）')
            else:
                ok = False
                print(f'  [FAIL] 全画布零命中 ⇒ 命中判定失效（模块接入可能有问题）')
        except Exception as e:
            ok = False; print('  解析失败', e)
    finally:
        try: cdp_helper.release_page(pg)
        except Exception: pass
    print('\n结论:', 'PASS' if ok else 'FAIL')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
# -*- coding: utf-8 -*-
"""全参数扫描：找「遮罩边界位移 ≠ 内容位移」的参数。

用户要的效果：向右拖分屏线时，右侧画面也向右移动（头部留在画面内）。
视觉上成立条件 = 遮罩边界移动量 与 被遮内容移动量 **不同**：
  · 相同 ⇒ 整块一起平移，线在屏幕上的位置不变（等于没分屏）
  · 边界动、内容不动 ⇒ 纯裁切（= 现在的 Param373）
  · 边界动 + 内容同向但**不同量** ⇒ 产生「跟随」的视觉差异 ← 要找的

做法：对全 582 个参数，各设 lo/hi，测：
  A. 632（分屏线本体）顶点 x 位移
  B. 25 个被 633(FanMeng) 遮罩的内容件包围盒 x 位移
输出「A 与 B 不同」的参数列表。
"""
import json, os, sys, time
ROOT=r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0,os.path.join(ROOT,"scripts","diag")); sys.path.insert(0,os.path.join(ROOT,"scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import poc_cdp

JS = r"""
(() => {
  const c=window.__pocCore();
  const m=c._model, d=m.drawables, p=m.parameters;

  // 被 633 遮罩的件
  const USERS=[];
  for(let i=0;i<d.count;i++){
    const mc=d.maskCounts[i]||0, arr=d.masks[i];
    if(!arr) continue;
    for(let k=0;k<mc;k++){ if(arr[k]===633){ USERS.push(i); break; } }
  }

  function metrics(){
    m.update();
    // 632 的左边界 x（最小 x）
    const v632=d.vertexPositions[632];
    let bnd=Infinity;
    for(let k=0;k+1<v632.length;k+=2) bnd=Math.min(bnd,v632[k]);
    // 内容件包围盒中心 x
    let sx=0,sn=0;
    for(const i of USERS){
      const v=d.vertexPositions[i];
      if(!v) continue;
      for(let k=0;k+1<v.length;k+=2){ sx+=v[k]; sn++; }
    }
    return {bnd:+bnd.toFixed(3), ctx:+(sx/Math.max(sn,1)).toFixed(3)};
  }

  const out={count:p.count, users:USERS.length, hits:[]};
  const orig=[];
  for(let i=0;i<p.count;i++) orig.push(p.values[i]);

  for(let pid=0;pid<p.count;pid++){
    let lo,hi;
    try{ lo=p.minimumValues[pid]; hi=p.maximumValues[pid]; }catch(e){ continue; }
    if(!(hi>lo)) continue;
    p.values[pid]=lo; const A=metrics();
    p.values[pid]=hi; const B=metrics();
    p.values[pid]=orig[pid];
    const dB=+(B.bnd-A.bnd).toFixed(3);   // 边界位移
    const dC=+(B.ctx-A.ctx).toFixed(3);   // 内容位移
    if(Math.abs(dB)>0.05 || Math.abs(dC)>0.05){
      out.hits.push([pid, p.ids[pid], +lo.toFixed(2), +hi.toFixed(2), dB, dC,
                     +(dB-dC).toFixed(3)]);
    }
  }
  m.update();
  return JSON.stringify(out);
})()
"""

def main():
    pg=poc_cdp.open_poc_page("http://127.0.0.1:5199/",win=(1200,900),tag="scan")
    try:
        time.sleep(6)
        pg.ev("String(window.__pocGoto('ougen_8'))")
        for i in range(40):
            time.sleep(0.6)
            d=pg.ev("JSON.stringify(window.__pocDiag())")
            if d and "ougen_8" in d and "\"state\":\"loaded\"" in d: break
        print("扫描 582 参数中（每个 2 次 update）...")
        j=json.loads(pg.ev(JS))
        print("被遮内容件数:",j["users"])
        hits=j["hits"]
        print("能影响边界或内容的参数数:",len(hits))
        print()
        print("%-6s %-16s %-14s %-10s %-10s %s"%("idx","name","range","Δ边界","Δ内容","Δ差"))
        # 按 |Δ差| 排序
        hits.sort(key=lambda r:-abs(r[6]))
        for r in hits[:25]:
            print("%-6s %-16s [%s,%s] %-10s %-10s %s"%(r[0],r[1],r[2],r[3],r[4],r[5],r[6]))
        out=os.path.join(ROOT,".diag","split_scan.json")
        json.dump(hits,open(out,"w",encoding="utf-8"),ensure_ascii=False,indent=1)
        print("\nwritten:",out)
    finally: pg.close()

if __name__=="__main__": main()
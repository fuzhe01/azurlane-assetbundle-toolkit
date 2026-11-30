# -*- coding: utf-8 -*-
"""验证 582/108078 轮描述的核心机制：
「初始只有左边画面，拖拽分屏线拉出右边画面」。

即：右半画面是**本来就存在、被遮住**的。拖动分屏线 → 右侧内容露出。

判据：
  ① Param373 各档下，右侧区域是否真的出现**不同的内容**（不是同一画面被切）
  ② 25 个被遮件的 opacity 是否应该随某参数变为 >0
  ③ 关键：是否存在某个参数让 25 件 opacity 从 0 → >0 （= 右侧画面出现）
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
  const USERS=[573,574,575,576,577,587,588,590,591,592,604,608,610,611,612,613,614,620,621,622,626,627,628,631,780];
  function findIdx(n){ for(let i=0;i<p.count;i++){ if(p.ids[i]===n) return i; } return -1; }
  function opSum(){
    m.update();
    let s=0, nz=0;
    for(const i of USERS){ const o=d.opacities[i]; s+=o; if(o>0.01) nz++; }
    return {sum:+s.toFixed(3), nz};
  }
  const out={userCount:USERS.length};
  const orig=[];
  for(let i=0;i<p.count;i++) orig.push(p.values[i]);

  // ① 基线
  out.base=opSum();

  // ② 全参数扫描：哪些参数能让 25 件 opacity 之和变大
  const hits=[];
  for(let pid=0;pid<p.count;pid++){
    let lo,hi;
    try{ lo=p.minimumValues[pid]; hi=p.maximumValues[pid]; }catch(e){ continue; }
    if(!(hi>lo)) continue;
    p.values[pid]=lo; const A=opSum();
    p.values[pid]=hi; const B=opSum();
    p.values[pid]=orig[pid];
    if(Math.abs(B.sum-A.sum)>0.01 || B.nz!==A.nz){
      hits.push([pid, p.ids[pid], A.sum, B.sum, A.nz, B.nz]);
    }
  }
  m.update();
  out.opacityDrivers=hits.sort((a,b)=>Math.abs(b[3]-b[2])-Math.abs(a[3]-a[2])).slice(0,20);

  // ③ Param373 各档下 25 件 opacity
  const i373=findIdx('Param373');
  out.p373=[];
  for(const v of [0,5,10,15,20]){
    p.values[i373]=v;
    const s=opSum();
    out.p373.push({v, sum:s.sum, nz:s.nz});
  }
  p.values[i373]=orig[i373];
  m.update();
  return JSON.stringify(out);
})()
"""

def main():
    pg=poc_cdp.open_poc_page("http://127.0.0.1:5199/",win=(1200,900),tag="op")
    try:
        time.sleep(6)
        pg.ev("String(window.__pocGoto('ougen_8'))")
        for i in range(40):
            time.sleep(0.6)
            d=pg.ev("JSON.stringify(window.__pocDiag())")
            if d and "ougen_8" in d and "\"state\":\"loaded\"" in d: break
        print("扫描 582 参数，找能让 25 件 opacity 变大的...")
        j=json.loads(pg.ev(JS))
        print("基线 opacity 和=%s 非零件数=%s"%(j["base"]["sum"], j["base"]["nz"]))
        print()
        print("=== 能改变这 25 件 opacity 的参数 ===")
        if not j["opacityDrivers"]:
            print("  （无）")
        for r in j["opacityDrivers"]:
            print("  idx=%-4s %-14s sum %.3f→%.3f  nz %d→%d"%(r[0],r[1],r[2],r[3],r[4],r[5]))
        print()
        print("=== Param373 各档 ===")
        for s in j["p373"]:
            print("  v=%-4s sum=%-8s 非零件数=%s"%(s["v"],s["sum"],s["nz"]))
    finally: pg.close()

if __name__=="__main__": main()
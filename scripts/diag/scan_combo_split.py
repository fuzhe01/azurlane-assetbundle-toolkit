# -*- coding: utf-8 -*-
"""两参数组合扫描：找「线动 + 内容跟随」的组合。

单参数已扫完（17 个候选，视觉都不对）。真源里分屏可能由**两个参数同时驱动**：
一个移动遮罩边界，另一个移动内容。

做法：
  · 固定「线参数」= Param373，扫 3 档 (4, 10, 16)
  · 对每个候选内容参数（能移动 25 个内容件的），配 3 档
  · 计算：内容位移 / 边界位移 的比例是否稳定且非零
若某组合的比例稳定 ⇒ 两者同步 ⇒ 视觉上「内容跟着线走」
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
  const USERS=[];
  for(let i=0;i<d.count;i++){
    const mc=d.maskCounts[i]||0, arr=d.masks[i];
    if(!arr) continue;
    for(let k=0;k<mc;k++){ if(arr[k]===633){ USERS.push(i); break; } }
  }
  function findIdx(n){ for(let i=0;i<p.count;i++){ if(p.ids[i]===n) return i; } return -1; }
  function metrics(){
    m.update();
    const v=d.vertexPositions[632];
    let bnd=Infinity;
    for(let k=0;k+1<v.length;k+=2) bnd=Math.min(bnd,v[k]);
    let sx=0,sn=0;
    for(const i of USERS){ const vv=d.vertexPositions[i]; if(!vv) continue;
      for(let k=0;k+1<vv.length;k+=2){ sx+=vv[k]; sn++; } }
    return {bnd:+bnd.toFixed(3), ctx:+(sx/Math.max(sn,1)).toFixed(3)};
  }
  const iLine=findIdx('Param373');
  const ORIG=p.values.slice(0,p.count);
  // 内容参数候选：扫描时已知能移动内容的
  const CANDS=['Param346','Param347','Param372','Param349','Param388','Param338','Param339','Param351'];
  const out=[];
  for(const cn of CANDS){
    const ci=findIdx(cn);
    if(ci<0) continue;
    const row={name:cn, pts:[]};
    for(const lv of [4,10,16]){
      p.values[iLine]=lv;
      // 内容参数取固定 mid，看不同线值下的内容位置是否一致（应一致，因为内容参数没变）
      const mm=metrics();
      row.pts.push({lv, bnd:mm.bnd, ctx:mm.ctx});
    }
    // 内容参数两端
    p.values[iLine]=10;
    p.values[ci]=p.minimumValues[ci]; const lo=metrics();
    p.values[ci]=p.maximumValues[ci]; const hi=metrics();
    row.contentSwing=+(hi.ctx-lo.ctx).toFixed(3);
    row.bndSwing=+(hi.bnd-lo.bnd).toFixed(3);
    out.push(row);
    p.values[ci]=ORIG[ci];
  }
  for(let i=0;i<p.count;i++) p.values[i]=ORIG[i];
  m.update();
  return JSON.stringify(out);
})()
"""

def main():
    pg=poc_cdp.open_poc_page("http://127.0.0.1:5199/",win=(1200,900),tag="combo")
    try:
        time.sleep(6)
        pg.ev("String(window.__pocGoto('ougen_8'))")
        for i in range(40):
            time.sleep(0.6)
            d=pg.ev("JSON.stringify(window.__pocDiag())")
            if d and "ougen_8" in d and "\"state\":\"loaded\"" in d: break
        j=json.loads(pg.ev(JS))
        for r in j:
            print("%-10s 内容摆幅=%-8s 边界摆幅=%-8s  三档线位置: %s"%(
                r["name"], r["contentSwing"], r["bndSwing"],
                " ".join("v%d:b%.1f/c%.1f"%(p["lv"],p["bnd"],p["ctx"]) for p in r["pts"])))
    finally: pg.close()

if __name__=="__main__": main()
# -*- coding: utf-8 -*-
"""方案验证：页面层「随遮罩边界同步平移被遮内容」能否产生用户要的效果。

原理：
  Param373 移动 FanMeng(633) 的左边界（x 从 25.34 → -17.56）
  被它遮罩的 25 件保持原位 ⇒ 视觉上右侧内容被"切掉"
  若我们让这 25 件**跟随边界做等量平移**，右侧内容就会跟着线走 ⇒ 头部始终在画面内

实现：在 core.update 之后，对这 25 件的顶点做额外平移（不写回 moc3，只在渲染前偏移）。
本脚本先验证「平移多少」：边界位移 vs 期望内容位移。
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
  let idx=-1;
  for(let i=0;i<p.count;i++){ try{ if(p.ids[i]==='Param373'){idx=i;break;} }catch(e){} }
  const USERS=[573,574,575,576,577,587,588,590,591,592,604,608,610,611,612,613,614,620,621,622,626,627,628,631,780];
  const out={idx, users:USERS.length};

  function boundaryX(){
    m.update();
    const v=d.vertexPositions[633];
    // 左边界 = x 最小的两点
    let mn=Infinity;
    for(let k=0;k+1<v.length;k+=2) mn=Math.min(mn,v[k]);
    return +mn.toFixed(3);
  }
  function usersBounds(){
    m.update();
    let x0=Infinity,x1=-Infinity,y0=Infinity,y1=-Infinity;
    for(const i of USERS){
      const v=d.vertexPositions[i];
      for(let k=0;k+1<v.length;k+=2){
        x0=Math.min(x0,v[k]); x1=Math.max(x1,v[k]);
        y0=Math.min(y0,v[k+1]); y1=Math.max(y1,v[k+1]);
      }
    }
    return {x0:+x0.toFixed(2),x1:+x1.toFixed(2),y0:+y0.toFixed(2),y1:+y1.toFixed(2)};
  }
  const orig=p.values[idx];
  out.samples=[];
  for(const v of [0,5,10,15,20]){
    p.values[idx]=v;
    out.samples.push({v, boundary:boundaryX(), users:usersBounds()});
  }
  p.values[idx]=orig;
  return JSON.stringify(out);
})()
"""

def main():
    pg=poc_cdp.open_poc_page("http://127.0.0.1:5199/",win=(1200,900),tag="plan")
    try:
        time.sleep(6)
        pg.ev("String(window.__pocGoto('ougen_8'))")
        for i in range(40):
            time.sleep(0.6)
            d=pg.ev("JSON.stringify(window.__pocDiag())")
            if d and "ougen_8" in d and "\"state\":\"loaded\"" in d: break
        j=json.loads(pg.ev(JS))
        print("被遮罩件数:",j.get("users"))
        print()
        print("%-4s %-10s %-42s"%("v","边界x","被遮内容包围盒"))
        for s in j["samples"]:
            b=s["users"]
            print("%-4s %-10s x[%s,%s] y[%s,%s]"%(s["v"],s["boundary"],b["x0"],b["x1"],b["y0"],b["y1"]))
        # 边界位移 vs 内容是否需要位移
        s0,s1=j["samples"][0],j["samples"][-1]
        print()
        print("边界位移:", round(s1["boundary"]-s0["boundary"],2))
        print("内容包围盒位移: x0 %s→%s (Δ%s)  x1 %s→%s (Δ%s)"%(
            s0["users"]["x0"],s1["users"]["x0"],round(s1["users"]["x0"]-s0["users"]["x0"],2),
            s0["users"]["x1"],s1["users"]["x1"],round(s1["users"]["x1"]-s0["users"]["x1"],2)))
    finally: pg.close()

if __name__=="__main__": main()
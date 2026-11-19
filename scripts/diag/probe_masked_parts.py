# -*- coding: utf-8 -*-
"""最终确认：这 25 件内容是什么？是不是「右半画面」的主体？

遮罩 633 结构：
  四点 (x_left, 15.06) (x_left, -11.93) (48.43, -12.06) (48.37, 15.18)
  ⇒ 左边界随 Param373 移动；右边界固定 48.43（远超画布右缘 14.29）
  ⇒ 遮罩覆盖「从线到画布外右侧」的区域

被遮 25 件的包围盒 [-27.47, 30.14]（跨度 57.6，画布仅 28.57）
  ⇒ 内容本身比画布宽一倍，两侧都大量溢出

本脚本：逐件列出这 25 件的名字/包围盒/opacity，
判断它们是「右半画面主体」还是「零散装饰」。
"""
import json, os, sys, time
ROOT=r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0,os.path.join(ROOT,"scripts","diag")); sys.path.insert(0,os.path.join(ROOT,"scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import poc_cdp

JS = r"""
(() => {
  const c=window.__pocCore();
  const m=c._model, d=m.drawables;
  m.update();
  const USERS=[];
  for(let i=0;i<d.count;i++){
    const mc=d.maskCounts[i]||0, arr=d.masks[i];
    if(!arr) continue;
    for(let k=0;k<mc;k++){ if(arr[k]===633){ USERS.push(i); break; } }
  }
  const rows=[];
  for(const i of USERS){
    const v=d.vertexPositions[i];
    let x0=Infinity,x1=-Infinity,y0=Infinity,y1=-Infinity;
    for(let k=0;k+1<v.length;k+=2){
      x0=Math.min(x0,v[k]);x1=Math.max(x1,v[k]);
      y0=Math.min(y0,v[k+1]);y1=Math.max(y1,v[k+1]);
    }
    const pi=d.parentPartIndices?d.parentPartIndices[i]:-1;
    rows.push({
      idx:i,
      id:d.ids?d.ids[i]:'',
      part:(m.parts&&m.parts.ids)?m.parts.ids[pi]:pi,
      op:+(d.opacities[i]).toFixed(3),
      x:[+x0.toFixed(2),+x1.toFixed(2)],
      y:[+y0.toFixed(2),+y1.toFixed(2)],
      vtx:(v.length/2)|0
    });
  }
  return JSON.stringify(rows);
})()
"""

def main():
    pg=poc_cdp.open_poc_page("http://127.0.0.1:5199/",win=(1200,900),tag="who")
    try:
        time.sleep(6)
        pg.ev("String(window.__pocGoto('ougen_8'))")
        for i in range(40):
            time.sleep(0.6)
            d=pg.ev("JSON.stringify(window.__pocDiag())")
            if d and "ougen_8" in d and "\"state\":\"loaded\"" in d: break
        rows=json.loads(pg.ev(JS))
        print("%-5s %-14s %-14s %-6s %-20s %-20s %s"%("idx","drawable","part","op","x范围","y范围","顶点"))
        for r in rows:
            print("%-5d %-14s %-14s %-6.2f [%7.2f,%7.2f] [%7.2f,%7.2f] %d"%(
                r["idx"], r["id"][:14], str(r["part"])[:14], r["op"],
                r["x"][0], r["x"][1], r["y"][0], r["y"][1], r["vtx"]))
        print()
        print("总件数:", len(rows), " 不透明度>0 的:", sum(1 for r in rows if r["op"]>0.01))
    finally: pg.close()

if __name__=="__main__": main()
# -*- coding: utf-8 -*-
"""FanMeng(633) 遮罩了谁？被遮的件在 Param373 变化时怎么动？

用户要的效果「右侧画面跟着平移，头部始终可见」若存在，
必然表现为「被遮罩的那批件，其位置随 Param373 平移」。
"""
import json, os, sys, time
ROOT=r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0,os.path.join(ROOT,"scripts","diag")); sys.path.insert(0,os.path.join(ROOT,"scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import poc_cdp

JS = r"""
(() => {
  const c=%s;
  const m=c._model, d=m.drawables, p=m.parameters;
  let idx=-1;
  for(let i=0;i<p.count;i++){ try{ if(p.ids[i]==='Param373'){idx=i;break;} }catch(e){} }
  const out={idx};

  // 哪些件把 633 当遮罩
  const users=[];
  for(let i=0;i<d.count;i++){
    const mc=d.maskCounts[i]||0, arr=d.masks[i];
    if(!arr) continue;
    for(let k=0;k<mc;k++){ if(arr[k]===633){ users.push(i); break; } }
  }
  out.maskUsers=users;
  out.maskUsersCount=users.length;

  function centers(){
    m.update();
    const o={};
    for(const i of users){
      const v=d.vertexPositions[i];
      if(!v||v.length<2) continue;
      let sx=0,n=0;
      for(let k=0;k+1<v.length;k+=2){ sx+=v[k]; n++; }
      o[i]=+(sx/n).toFixed(3);
    }
    return o;
  }
  const orig=p.values[idx];
  p.values[idx]=0;  const A=centers();
  p.values[idx]=20; const B=centers();
  p.values[idx]=orig;

  // 比较
  const moved=[];
  for(const i in A){
    const dd=B[i]-A[i];
    if(Math.abs(dd)>0.05) moved.push([+i, +dd.toFixed(3), A[i], B[i]]);
  }
  moved.sort((a,b)=>Math.abs(b[1])-Math.abs(a[1]));
  out.moved=moved;
  // 未动的件（右侧内容可能在这里）
  const still=[];
  for(const i in A){ const dd=B[i]-A[i]; if(Math.abs(dd)<=0.05) still.push([+i, A[i]]); }
  out.still=still;
  return JSON.stringify(out);
})()
"""

def main():
    pg=poc_cdp.open_poc_page("http://127.0.0.1:5199/",win=(1200,900),tag="mu")
    try:
        time.sleep(6)
        pg.ev("String(window.__pocGoto('ougen_8'))")
        for i in range(40):
            time.sleep(0.6)
            d=pg.ev("JSON.stringify(window.__pocDiag())")
            if d and "ougen_8" in d and "\"state\":\"loaded\"" in d: break
        j=json.loads(pg.ev(JS % "window.__pocCore()"))
        print("Param373 idx:",j.get("idx"))
        print("被 FanMeng 遮罩的件数:",j.get("maskUsersCount"))
        print("件列表:",j.get("maskUsers"))
        print()
        print("=== 随 Param373 平移的件 (dx, A, B) ===")
        for m_ in (j.get("moved") or [])[:15]: print("  idx=%-5s dx=%+8.3f  %s → %s"%tuple(m_))
        print()
        print("=== 不动的件 ===")
        for m_ in (j.get("still") or [])[:15]: print("  idx=%-5s cx=%s"%tuple(m_))
    finally: pg.close()

if __name__=="__main__": main()
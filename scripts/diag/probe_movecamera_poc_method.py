# -*- coding: utf-8 -*-
"""裁决：页面里用 core.update() 探测 MoveCamera，能否得到 600 件（PoC 结果）？

背景：
  PARAM_DRAWABLES['ougen_8']['MoveCamera'] = [13,19,39,40]  ← 旧探测（im.update）
  PoC 探测结果 = 600 件                                     ← core.update
差 150 倍。本脚本在**页面**里用 core.update 复现 PoC 的探测，
看页面到底能不能测出 600 件 —— 若能，说明页面其实支持，只是探测方法不同。
"""
import json, os, sys, time
ROOT=r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0,os.path.join(ROOT,"scripts","diag")); sys.path.insert(0,os.path.join(ROOT,"scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import poc_cdp

JS = r"""
(() => {
  const c=window.__l2CoreRef();
  if(!c) return JSON.stringify({err:'NO_CORE'});
  const m=c._model, p=m.parameters, d=m.drawables;
  let idx=-1;
  for(let i=0;i<p.count;i++){ try{ if(p.ids[i]==='MoveCamera'){idx=i;break;} }catch(e){} }
  if(idx<0) return JSON.stringify({err:'NO_IDX'});

  // ★ 完全照 PoC 的方法：setParameterValueByIndex + core.update() + 读顶点中心
  function snap(){
    c.update();
    const out=[];
    for(let i=0;i<d.count;i++){
      const v=d.vertexPositions[i];
      let sx=0,sy=0,n=0;
      for(let k=0;k+1<v.length;k+=2){ sx+=v[k]; sy+=v[k+1]; n++; }
      out.push([sx/n, sy/n]);
    }
    return out;
  }
  const lo=c.getParameterMinimumValue(idx), hi=c.getParameterMaximumValue(idx);
  const orig=p.values[idx];
  c.setParameterValueByIndex(idx, lo); const A=snap();
  c.setParameterValueByIndex(idx, hi); const B=snap();
  c.setParameterValueByIndex(idx, orig);

  const moved=[];
  for(let i=0;i<A.length;i++){
    const dd=Math.abs(B[i][0]-A[i][0])+Math.abs(B[i][1]-A[i][1]);
    if(dd>0.05) moved.push([i,+dd.toFixed(3)]);
  }
  moved.sort((a,b)=>b[1]-a[1]);
  return JSON.stringify({idx, lo, hi, drawCount:d.count,
                         movedCount:moved.length, top:moved.slice(0,12)});
})()
"""

def main():
    print("=== PAGE（core.update 探测）===")
    pg=poc_cdp.open_poc_page("http://127.0.0.1:8778/gallery_v2/?ship=ougen_8",win=(1200,900),tag="probe")
    try:
        for i in range(60):
            time.sleep(1)
            if pg.ev("String(typeof window.__l2Rows)")=="function": break
        pg.ev("(()=>{const t=document.getElementById('mTabs');const e=t&&Array.from(t.children).find(c=>c.dataset.k==='live2d');if(e)e.click();return 1})()")
        for i in range(60):
            time.sleep(1)
            if pg.ev("(()=>{try{const c=window.__l2CoreRef&&window.__l2CoreRef();return c?String(c.getParameterCount()):'0'}catch(e){return '0'}})()")=="582": break
        print(json.dumps(json.loads(pg.ev(JS)),ensure_ascii=False,indent=1)[:1200])
    finally: pg.close()

if __name__=="__main__": main()
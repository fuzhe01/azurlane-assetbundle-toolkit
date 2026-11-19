# -*- coding: utf-8 -*-
"""完整驱动签名比对：页面哪个参数 = PoC 的 MoveCamera？

## 方法
PoC 签名（.diag/cubism_fw/ougen8_mech.json）：
  MoveCamera -1→+1 驱动 600 件，每件有 dx/dy。

页面：对每个候选参数（Param147/148/149/162/373）设 min→max，
扫全部 842 件的顶点中心位移，得到各自的驱动集。

判据：与 PoC 600 件签名**交集最大 / 位移向量最接近**者 = 页面里的对应参数。

## 为什么需要这个
单看 632 不够（多个参数都驱动它，但视觉不同：遮罩/旋转/分屏）。
完整签名（600 件的协同位移）才是唯一标识。
"""
import json, os, sys, time
ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0, os.path.join(ROOT,"scripts","diag"))
sys.path.insert(0, os.path.join(ROOT,"scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import poc_cdp

BASE = "http://127.0.0.1:8778/gallery_v2"
CAND = ["Param147","Param148","Param149","Param162","Param373"]

# 页面内：对指定参数扫全 drawable 位移
SCAN = r"""
(() => {
  const c=window.__l2CoreRef();
  const pid=%s;
  const idx=c.getParameterIndex(pid);
  if(idx<0||idx>=c.getParameterCount()) return JSON.stringify({err:'NO_IDX'});
  function snap(){
    c.update();
    const out=[];
    for(let i=0;i<c.getDrawableCount();i++){
      const p=c.getDrawableVertexPositions(i);
      let sx=0,sy=0,n=0;
      for(let k=0;k+1<p.length;k+=2){ sx+=p[k]; sy+=p[k+1]; n++; }
      out.push([sx/n, sy/n]);
    }
    return out;
  }
  const lo=c.getParameterMinimumValue(idx), hi=c.getParameterMaximumValue(idx);
  c.setParameterValueByIndex(idx,lo); const A=snap();
  c.setParameterValueByIndex(idx,hi); const B=snap();
  c.setParameterValueByIndex(idx,0);
  return JSON.stringify({pid, idx, lo, hi, A, B});
})()
"""


def main():
    # 读 PoC 签名
    poc = json.load(open(os.path.join(ROOT,".diag","cubism_fw","ougen8_mech.json"),encoding="utf-8"))
    mc = {m["idx"]: m for m in poc["MoveCamera"]["moved"]}
    poc_idx = set(mc)
    print("PoC MoveCamera 驱动件数:", len(poc_idx))
    print("PoC 632 dx:", mc.get(632,{}).get("dx"))

    pg = poc_cdp.open_poc_page(BASE+"/?ship=ougen_8",win=(1200,900),tag="sig2")
    try:
        for i in range(90):
            time.sleep(1.0)
            if pg.ev("String(typeof window.__l2Rows)")=="function": break
        pg.ev("(()=>{const t=document.getElementById('mTabs');const e=t&&Array.from(t.children).find(c=>c.dataset.k==='live2d');if(e)e.click();return 1})()")
        for i in range(60):
            time.sleep(1.0)
            if pg.ev("(typeof window.__l2CoreRef==='function'&&!!window.__l2CoreRef())?'y':'n'")=="y": break
        pg.ev("(typeof window.__l2play==='function')?window.__l2play('idle8'):0")
        time.sleep(2.0)

        results=[]
        for pn in CAND:
            raw=pg.ev(SCAN % json.dumps(pn))
            d=json.loads(raw)
            if d.get("err"):
                print("%s: %s"%(pn,d["err"])); continue
            A,B=d["A"],d["B"]
            moved={}
            for i,(a,b) in enumerate(zip(A,B)):
                dx=b[0]-a[0]; dy=b[1]-a[1]
                if abs(dx)+abs(dy)>0.5: moved[i]=(dx,dy)
            inter = poc_idx & set(moved)
            # 位移向量一致性：对交集件，比较 dx 方向/量级
            agree=0
            for i in inter:
                pd = mc[i]["dx"]
                md = moved[i][0]
                if pd*md>0 and abs(abs(md)-abs(pd))<max(3,abs(pd)*0.5): agree+=1
            results.append({"param":pn,"idx":d["idx"],"moved":len(moved),
                            "intersect":len(inter),"agree":agree,
                            "poc_total":len(poc_idx)})
            print("%-10s 驱动=%-4d 与PoC交集=%-4d 位移一致=%-4d  覆盖率=%.1f%%"%(
                pn,len(moved),len(inter),agree,100*len(inter)/len(poc_idx)))
        results.sort(key=lambda r:-r["agree"])
        print("\n=== 排名（按位移一致数）===")
        for r in results: print(" ",r["param"],r["agree"])
        out=os.path.join(ROOT,".diag","signature_match.json")
        with open(out,"w",encoding="utf-8") as f: json.dump(results,f,ensure_ascii=False,indent=2)
        print("written:",out)
    finally: pg.close()

if __name__=="__main__": main()
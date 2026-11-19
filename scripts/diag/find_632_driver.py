# -*- coding: utf-8 -*-
"""系统定位：页面里哪个参数驱动 632 位移 15.6（PoC MoveCamera 的签名）。

不再盲试。方法：
  1. PoC 签名 = MoveCamera -1→+1 时，632 顶点 dx=+15.633（记录）
  2. 页面：遍历全部 582 个参数，对每个设 min→max，读 632 顶点 dx
  3. 找出 dx≈15.6 的参数 —— 那就是页面里 MoveCamera 的对应参数

这是纯数据比对，不依赖截图判读。
"""
import json, os, sys, time
ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0, os.path.join(ROOT,"scripts","diag"))
sys.path.insert(0, os.path.join(ROOT,"scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import poc_cdp

BASE = "http://127.0.0.1:8778/gallery_v2"

# 在页面内：遍历所有参数，测每个参数 min/max 下 632 顶点的 x 位移
JS = r"""
(() => {
  const c=window.__l2CoreRef();
  const n=c.getParameterCount();
  const out=[];
  const idx632 = 632;
  function x632(){ const p=c.getDrawableVertexPositions(idx632); return p?p[0]:null; }
  // 原始值
  const orig=[]; for(let i=0;i<n;i++) orig.push(c.getParameterValueByIndex(i));
  for(let pid=0;pid<n;pid++){
    let lo,hi;
    try{ lo=c.getParameterMinimumValue(pid); hi=c.getParameterMaximumValue(pid); }catch(e){ continue; }
    if(!(hi>lo)) continue;
    // 只测幅度够大的（跳过微小范围）
    c.setParameterValueByIndex(pid,lo); c.update(); const a=x632();
    c.setParameterValueByIndex(pid,hi); c.update(); const b=x632();
    if(a!==null && b!==null && Math.abs(b-a)>0.5){
      let nm=''; try{ nm=c._model.parameters.ids[pid]||''; }catch(e){}
      out.push([pid, nm, +lo.toFixed(2), +hi.toFixed(2), +a.toFixed(3), +b.toFixed(3), +(b-a).toFixed(3)]);
    }
    c.setParameterValueByIndex(pid, orig[pid]);
  }
  c.update();
  return JSON.stringify(out);
})()
"""


def main():
    pg=poc_cdp.open_poc_page(BASE+"/?ship=ougen_8",win=(1200,900),tag="sig")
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
        print("扫描中（582 参数 × 2 次 update）...")
        raw=pg.ev(JS)
        rows=json.loads(raw)
        print("632 位移 >0.5 的参数数:", len(rows))
        # 按 |dx| 排序，找 ≈15.6 的
        rows.sort(key=lambda r:-abs(r[6]))
        print("\n=== 位移最大的前 20 ===")
        print("%-6s %-22s %-14s %-10s %-10s %s"%("idx","name","range","x@lo","x@hi","dx"))
        for r in rows[:20]:
            print("%-6s %-22s [%s,%s] %-10s %-10s %+.3f"%(r[0],r[1],r[2],r[3],r[4],r[5],r[6]))
        out=os.path.join(ROOT,".diag","ougen8_632_drivers.json")
        with open(out,"w",encoding="utf-8") as f: json.dump(rows,f,ensure_ascii=False,indent=2)
        print("\nwritten:",out)
    finally: pg.close()

if __name__=="__main__": main()
# -*- coding: utf-8 -*-
"""MoveCamera 在 moc3 里到底绑定到哪些「部件的 keyform」？

之前只测顶点位移。本脚本查：
  1. MoveCamera 的 keyCounts（每个部件的关键帧数）
  2. 哪些部件（parts）被它驱动
  3. 是否有 physics3 引用 MoveCamera

关键问题：如果 keyCounts 显示它在**部件级**有绑定，那页面不响应就是 core 的部件求值问题。
"""
import json, os, sys, time
ROOT=r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0,os.path.join(ROOT,"scripts","diag")); sys.path.insert(0,os.path.join(ROOT,"scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import poc_cdp

# PoC 侧（已验证 MoveCamera 有效）
JS = r"""
(() => {
  const c=window.__pocCore();
  const m=c._model, p=m.parameters;
  let idx=-1;
  for(let i=0;i<p.count;i++){ try{ if(p.ids[i]==='MoveCamera'){idx=i;break;} }catch(e){} }
  const out={idx, keyCount:p.keyCounts[idx]};
  // keyValues 是扁平的，按 keyCount 切分
  // 找出这个参数在 keyValues 里对应的那段
  let off=0;
  for(let i=0;i<idx;i++) off += p.keyCounts[i];
  out.keyOffset=off;
  const kv=p.keyValues;
  if(kv){
    out.keySlice = Array.from(kv.slice ? kv.slice(off, off+Math.min(p.keyCounts[idx],10)) : []).map(x=>+x.toFixed?.(3)||x);
  }
  // repeats
  out.repeat = p.repeats ? p.repeats[idx] : null;
  // 默认/最小/最大
  out.def=+p.defaultValues[idx].toFixed(3);
  out.min=+p.minimumValues[idx].toFixed(3);
  out.max=+p.maximumValues[idx].toFixed(3);
  return JSON.stringify(out);
})()
"""

def main():
    pg=poc_cdp.open_poc_page("http://127.0.0.1:5199/",win=(1200,900),tag="kv")
    try:
        time.sleep(6)
        pg.ev("String(window.__pocGoto('ougen_8'))")
        for i in range(40):
            time.sleep(0.6)
            d=pg.ev("JSON.stringify(window.__pocDiag())")
            if d and "ougen_8" in d and "\"state\":\"loaded\"" in d: break
        print("=== POC (MoveCamera 有效) ===")
        print(json.dumps(json.loads(pg.ev(JS)),ensure_ascii=False,indent=1))
    finally: pg.close()

if __name__=="__main__": main()
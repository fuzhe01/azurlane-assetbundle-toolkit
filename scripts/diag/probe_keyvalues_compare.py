# -*- coding: utf-8 -*-
"""终极对比：页面 vs PoC 的 MoveCamera keyValues 内容是否逐字节相同。

若相同 ⇒ core 求值路径问题（无法在 Web 层解决）
若不同 ⇒ 加载时数据被改了（可尝试修复）
"""
import json, os, sys, time
ROOT=r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0,os.path.join(ROOT,"scripts","diag")); sys.path.insert(0,os.path.join(ROOT,"scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import poc_cdp

JS = r"""
(() => {
  const c=%s;
  const m=c._model, p=m.parameters;
  let idx=-1;
  for(let i=0;i<p.count;i++){ try{ if(p.ids[i]==='MoveCamera'){idx=i;break;} }catch(e){} }
  if(idx<0) return JSON.stringify({err:'NO_IDX'});
  const out={idx, kc:p.keyCounts[idx], pc:p.count};
  // 精确算偏移
  let off=0; for(let i=0;i<idx;i++) off+=p.keyCounts[i];
  out.off=off;
  const kv=p.keyValues;
  out.kvLen = kv? kv.length : null;
  // 取该参数那一段（JSON 化，兼容对象数组）
  if(kv && kv.length){
    const seg=[];
    for(let k=off;k<off+p.keyCounts[idx] && k<kv.length;k++) seg.push(kv[k]||null);
    out.seg=seg;
  }
  return JSON.stringify(out);
})()
"""

def get(url, expr, tag, prep):
    pg=poc_cdp.open_poc_page(url,win=(1200,900),tag=tag)
    try:
        prep(pg)
        return json.loads(pg.ev(JS % expr))
    finally: pg.close()

def prep_page(pg):
    for i in range(60):
        time.sleep(1)
        if pg.ev("String(typeof window.__l2Rows)")=="function": break
    pg.ev("(()=>{const t=document.getElementById('mTabs');const e=t&&Array.from(t.children).find(c=>c.dataset.k==='live2d');if(e)e.click();return 1})()")
    for i in range(50):
        time.sleep(1)
        if pg.ev("(()=>{try{const c=window.__l2CoreRef&&window.__l2CoreRef();return c?String(c.getParameterCount()):'0'}catch(e){return '0'}})()")=="582": break

def prep_poc(pg):
    time.sleep(6)
    pg.ev("String(window.__pocGoto('ougen_8'))")
    for i in range(40):
        time.sleep(0.6)
        d=pg.ev("JSON.stringify(window.__pocDiag())")
        if d and "ougen_8" in d and "\"state\":\"loaded\"" in d: break

def main():
    a=get("http://127.0.0.1:8778/gallery_v2/?ship=ougen_8","window.__l2CoreRef()","k1",prep_page)
    b=get("http://127.0.0.1:5199/","window.__pocCore()","k2",prep_poc)
    print("PAGE:",json.dumps({k:a.get(k) for k in ('idx','kc','off','kvLen')},ensure_ascii=False))
    print("POC :",json.dumps({k:b.get(k) for k in ('idx','kc','off','kvLen')},ensure_ascii=False))
    print()
    print("PAGE seg:",json.dumps(a.get("seg"),ensure_ascii=False)[:400])
    print("POC  seg:",json.dumps(b.get("seg"),ensure_ascii=False)[:400])
    same = a.get("seg")==b.get("seg")
    print()
    print("★ keyValues 段是否相同:",same)
    if not same:
        print("  ⇒ 加载时数据不同，可尝试修复")
    else:
        print("  ⇒ 数据相同，差异在 core 求值路径")

if __name__=="__main__": main()
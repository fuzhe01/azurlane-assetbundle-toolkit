# -*- coding: utf-8 -*-
"""终极验证：页面里 core._model.update() 被调用时，MoveCamera 是否参与求值。

方法：给 core._model.update 打桩，在调用前后读参数值和关键 drawable 顶点。
同时验证：直接把值写进 parameters.values 数组，update 后顶点动不动。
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
  const m=c._model, p=m.parameters;
  // 找 MoveCamera 索引（自遍历）
  let idx=-1;
  for(let i=0;i<p.count;i++){ try{ if(p.ids[i]==='MoveCamera'){idx=i;break;} }catch(e){} }
  const out={idx, count:p.count};
  function v632(){ const v=m.drawables.vertexPositions[632]; return v?[+v[0].toFixed(3),+v[1].toFixed(3)]:null; }

  // 基线
  out.base={val:+p.values[idx].toFixed(3), v632:v632(), keyCnt:p.keyCounts[idx]};

  // 1) 直接写 values 数组 + update
  p.values[idx] = -1;
  m.update();
  out.directSet={val:+p.values[idx].toFixed(3), v632:v632()};

  p.values[idx] = 1;
  m.update();
  out.directSet2={val:+p.values[idx].toFixed(3), v632:v632()};

  // 2) 走 API + update
  c.setParameterValueByIndex(idx, -1);
  m.update();
  out.apiSet={val:+p.values[idx].toFixed(3), v632:v632()};

  // 3) 检查 keyValues 里 idx 的那组是否有非零目标值
  try{
    const kv=p.keyValues[idx];
    out.keyValuesSample = kv ? Array.from(kv).slice(0,12).map(x=>+x.toFixed?.(3)||x) : null;
  }catch(e){ out.keyValuesErr=String(e); }

  out.keyCounts63 = p.keyCounts[63];
  return JSON.stringify(out);
})()
"""

def main():
    pg=poc_cdp.open_poc_page("http://127.0.0.1:8778/gallery_v2/?ship=ougen_8",win=(1200,900),tag="ult")
    try:
        for i in range(60):
            time.sleep(1)
            if pg.ev("String(typeof window.__l2Rows)")=="function": break
        pg.ev("(()=>{const t=document.getElementById('mTabs');const e=t&&Array.from(t.children).find(c=>c.dataset.k==='live2d');if(e)e.click();return 1})()")
        for i in range(60):
            time.sleep(1)
            if pg.ev("(()=>{try{const c=window.__l2CoreRef&&window.__l2CoreRef();return c?String(c.getParameterCount()):'0'}catch(e){return '0'}})()")=="582": break
        print(json.dumps(json.loads(pg.ev(JS)),ensure_ascii=False,indent=1))
    finally: pg.close()

if __name__=="__main__": main()
# -*- coding: utf-8 -*-
"""最后假设：页面重建 model（走 hasMocConsistency 路径）后 MoveCamera 是否生效。

PoC：Moc.fromArrayBuffer + Moc.prototype.hasMocConsistency + Model.fromMoc
页面：Moc.fromArrayBuffer + Model.fromMoc（无 hasMocConsistency）

本脚本在页面里手工重建一个 core model，完全照 PoC 流程，测 MoveCamera。
"""
import json, os, sys, time
ROOT=r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0,os.path.join(ROOT,"scripts","diag")); sys.path.insert(0,os.path.join(ROOT,"scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import poc_cdp

JS = r"""
(async () => {
  const Core = window.Live2DCubismCore;
  if (!Core) return JSON.stringify({err:'NO_CORE_LIB'});
  const out = {};
  try {
    const r = await fetch('../../Live2D/ougen_8/ougen_8.moc3');
    out.fetchStatus = r.status;
    const buf = await r.arrayBuffer();
    out.bytes = buf.byteLength;

    // ★ 照 PoC：先 hasMocConsistency
    if (Core.Moc.prototype.hasMocConsistency) {
      out.consistency = Core.Moc.prototype.hasMocConsistency(buf);
    }
    const moc = Core.Moc.fromArrayBuffer(buf);
    out.mocOk = !!moc;
    const model = Core.Model.fromMoc(moc);
    out.modelOk = !!model;

    // 参数索引
    const p = model.parameters;
    let idx=-1;
    for(let i=0;i<p.count;i++){ try{ if(p.ids[i]==='MoveCamera'){idx=i;break;} }catch(e){} }
    out.idx = idx;
    out.paramCount = p.count;
    out.drawCount = model.drawables.count;

    function v632(){ const v=model.drawables.vertexPositions[632]; return v?[+v[0].toFixed(3),+v[1].toFixed(3)]:null; }
    p.values[idx]=-1; model.update(); out.m1=v632();
    p.values[idx]=1;  model.update(); out.p1=v632();
    out.moved = JSON.stringify(out.m1)!==JSON.stringify(out.p1);
  } catch(e) { out.err=String(e); }
  return JSON.stringify(out);
})()
"""

def main():
    pg=poc_cdp.open_poc_page("http://127.0.0.1:8778/gallery_v2/?ship=ougen_8",win=(1200,900),tag="re")
    try:
        for i in range(60):
            time.sleep(1)
            if pg.ev("String(typeof window.__l2Rows)")=="function": break
        pg.ev("(()=>{const t=document.getElementById('mTabs');const e=t&&Array.from(t.children).find(c=>c.dataset.k==='live2d');if(e)e.click();return 1})()")
        for i in range(60):
            time.sleep(1)
            if pg.ev("(()=>{try{const c=window.__l2CoreRef&&window.__l2CoreRef();return c?String(c.getParameterCount()):'0'}catch(e){return '0'}})()")=="582": break
        raw=pg.ev(JS, await_promise=True)
        print(json.dumps(json.loads(raw),ensure_ascii=False,indent=1))
    finally: pg.close()

if __name__=="__main__": main()
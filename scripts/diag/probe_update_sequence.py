# -*- coding: utf-8 -*-
"""最后一问：PoC 有效 vs 干净 core 无效，差别是否在 update 调用次数/顺序？

PoC 场景：freeze 后每次 stepDraw 手动 cm.update()
本脚本：用干净 core，设值后连续 update N 次，看顶点是否在第 N 次才变化。
"""
import json, os, sys, time
ROOT=r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0,os.path.join(ROOT,"scripts","diag")); sys.path.insert(0,os.path.join(ROOT,"scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import poc_cdp

JS = r"""
(async () => {
  const Core = window.__cleanCore;
  if(!Core) return JSON.stringify({err:'NO_CORE'});
  const r=await fetch('../../Live2D/ougen_8/ougen_8.moc3');
  const buf=await r.arrayBuffer();
  const model=Core.Model.fromMoc(Core.Moc.fromArrayBuffer(buf));
  const p=model.parameters, d=model.drawables;
  let idx=-1;
  for(let i=0;i<p.count;i++){ try{ if(p.ids[i]==='MoveCamera'){idx=i;break;} }catch(e){} }
  const out={idx};
  function v(){ const a=d.vertexPositions[632]; return a?[+a[0].toFixed(3),+a[1].toFixed(3)]:null; }
  p.values[idx]=-1;
  out.seq=[];
  for(let n=1;n<=6;n++){ model.update(); out.seq.push([n, v()]); }
  p.values[idx]=1;
  out.seqPlus=[];
  for(let n=1;n<=6;n++){ model.update(); out.seqPlus.push([n, v()]); }
  return JSON.stringify(out);
})()
"""

def main():
    pg=poc_cdp.open_poc_page("http://127.0.0.1:8778/gallery_v2/?ship=ougen_8",win=(1200,900),tag="seq")
    try:
        for i in range(60):
            time.sleep(1)
            if pg.ev("String(typeof window.__l2Rows)")=="function": break
        pg.ev("(()=>{const t=document.getElementById('mTabs');const e=t&&Array.from(t.children).find(c=>c.dataset.k==='live2d');if(e)e.click();return 1})()")
        for i in range(40):
            time.sleep(1)
            if pg.ev("(typeof window.__l2CoreRef==='function'&&!!window.__l2CoreRef())?'y':'n'")=="y": break
        # 先建干净 core
        setup=r"""
        (async()=>{ if(window.__cleanCore) return 'ALREADY';
          const f=document.createElement('iframe'); f.style.cssText='position:fixed;left:-9999px;width:1px;height:1px;border:0';
          document.body.appendChild(f); const d=f.contentDocument;
          const s=d.createElement('script'); s.src='./vendor/live2d/live2dcubismcore.min.js';
          await new Promise(rs=>{s.onload=rs}); d.head.appendChild(s); await new Promise(r2=>setTimeout(r2,300));
          window.__cleanCore=f.contentWindow.Live2DCubismCore; return typeof window.__cleanCore; })()
        """
        print("cleanCore:",pg.ev(setup, await_promise=True))
        print(json.dumps(json.loads(pg.ev(JS, await_promise=True)),ensure_ascii=False,indent=1))
    finally: pg.close()

if __name__=="__main__": main()
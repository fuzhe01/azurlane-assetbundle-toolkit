# -*- coding: utf-8 -*-
"""决定性实验：在页面里加载**独立的官方 core 脚本**（不用 pixi 那份），
用它新建 Model，测 MoveCamera 是否生效。

之前所有测试都用 pixel vendor 提供的 window.Live2DCubismCore。
本脚本用 <script> 注入一份干净的 live2dcubismcore.min.js（同文件不同实例），
若那份能驱动 ⇒ 根因就是 pixi 那份全局对象被改造过。
"""
import json, os, sys, time
ROOT=r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0,os.path.join(ROOT,"scripts","diag")); sys.path.insert(0,os.path.join(ROOT,"scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import poc_cdp

SETUP = r"""
(async () => {
  if (window.__cleanCore) return 'ALREADY';
  // 用 iframe 隔离加载一份干净 core，避免覆盖 window.Live2DCubismCore
  const f=document.createElement('iframe');
  f.style.cssText='position:fixed;left:-9999px;width:1px;height:1px;border:0';
  document.body.appendChild(f);
  const d=f.contentDocument;
  const s=d.createElement('script');
  s.src='./vendor/live2d/live2dcubismcore.min.js';
  const loaded=new Promise(rs=>{ s.onload=rs; });
  d.head.appendChild(s);
  await loaded;
  window.__cleanCore = f.contentWindow.Live2DCubismCore;
  return 'OK cleanCore=' + (typeof window.__cleanCore);
})()
"""

TEST = r"""
(async () => {
  const Core = window.__cleanCore;
  if (!Core) return JSON.stringify({err:'NO_CLEAN_CORE'});
  const out={coreKeys:Object.keys(Core).slice(0,8)};
  try{
    const r = await fetch('../../Live2D/ougen_8/ougen_8.moc3');
    const buf = await r.arrayBuffer();
    out.bytes=buf.byteLength;
    const moc = Core.Moc.fromArrayBuffer(buf);
    const model = Core.Model.fromMoc(moc);
    out.ok=!!model;
    const p = model.parameters, dr=model.drawables;
    let idx=-1;
    for(let i=0;i<p.count;i++){ try{ if(p.ids[i]==='MoveCamera'){idx=i;break;} }catch(e){} }
    out.idx=idx; out.pc=p.count; out.dc=dr.count;
    function v632(){ const v=dr.vertexPositions[632]; return v?[+v[0].toFixed(3),+v[1].toFixed(3)]:null; }
    model.update(); out.base=v632();
    p.values[idx]=-1; model.update(); out.m1=v632();
    p.values[idx]=1;  model.update(); out.p1=v632();
    out.moved = JSON.stringify(out.m1)!==JSON.stringify(out.p1);
  }catch(e){ out.err=String(e); }
  return JSON.stringify(out);
})()
"""

def main():
    pg=poc_cdp.open_poc_page("http://127.0.0.1:8778/gallery_v2/?ship=ougen_8",win=(1200,900),tag="clean")
    try:
        for i in range(60):
            time.sleep(1)
            if pg.ev("String(typeof window.__l2Rows)")=="function": break
        pg.ev("(()=>{const t=document.getElementById('mTabs');const e=t&&Array.from(t.children).find(c=>c.dataset.k==='live2d');if(e)e.click();return 1})()")
        for i in range(40):
            time.sleep(1)
            if pg.ev("(typeof window.__l2CoreRef==='function'&&!!window.__l2CoreRef())?'y':'n'")=="y": break
        print("setup:",pg.ev(SETUP, await_promise=True))
        raw=pg.ev(TEST, await_promise=True)
        print(json.dumps(json.loads(raw),ensure_ascii=False,indent=1))
    finally: pg.close()

if __name__=="__main__": main()
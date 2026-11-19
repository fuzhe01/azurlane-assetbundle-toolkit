# -*- coding: utf-8 -*-
"""验证假设：官方 framework 的 hasMocConsistency 调用是否"激活"了 keyform 绑定。

差异点：PoC(官方fw) 加载 moc3 时调 Moc.prototype.hasMocConsistency(mocBytes)；
        vendor 不调。
若页面里补调 hasMocConsistency 后，MoveCamera 开始驱动顶点 ⇒ 根因确认，最小修复。

方法：在页面里 fetch moc3 bytes，对 Moc.prototype.hasMocConsistency 调一次，
再设 MoveCamera ±1 扫顶点。
"""
import os, sys, time, json
ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0, os.path.join(ROOT, "scripts", "diag"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import poc_cdp

JS = r"""
(async () => {
  const c=window.__l2CoreRef();
  const idx=c.getParameterIndex('MoveCamera');
  function scan(){
    c.update();
    let n=0;
    for(let i=0;i<c.getDrawableCount();i++){
      const p=c.getDrawableVertexPositions(i);
      if(p && p.length>2){ n += p[0]; }
    }
    const q=c.getDrawableVertexPositions(632);
    return [n.toFixed(3), +q[0].toFixed(3)];
  }
  c.setParameterValueByIndex(idx,-1); const a=scan();
  c.setParameterValueByIndex(idx,1);  const b=scan();
  const out={before:{m1:a,p1:b}};

  // 补调 hasMocConsistency
  try {
    const r = await fetch('../Live2D/ougen_8/ougen_8.moc3');
    const buf = await r.arrayBuffer();
    const Core = window.Live2DCubismCore;
    out.hasFn = typeof Core.Moc.prototype.hasMocConsistency;
    out.consistency = Core.Moc.prototype.hasMocConsistency(buf);
  } catch(e) { out.err = String(e); }
  c.setParameterValueByIndex(idx,-1); const a2=scan();
  c.setParameterValueByIndex(idx,1);  const b2=scan();
  out.after={m1:a2,p1:b2};
  return JSON.stringify(out);
})()
"""


def main():
    pg = poc_cdp.open_poc_page("http://127.0.0.1:8778/gallery_v2/?ship=ougen_8", win=(1200,900), tag="hc")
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
        print(json.dumps(json.loads(pg.ev(JS, await_promise=True)), ensure_ascii=False, indent=2))
    finally:
        pg.close()

if __name__ == "__main__": main()
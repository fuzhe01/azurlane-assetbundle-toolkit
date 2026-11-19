# -*- coding: utf-8 -*-
"""页面 core：setParameterValueByIndex 到底写到哪里？core.update 读的又是哪里？

对比：
  core._model.parameters.values[63]  （内部数组，update/keyform 真正读的）
  core.getParameterValueByIndex(63)  （包装 API 返回值）
设值前后各读一次。若两者不一致 ⇒ vendor 的 set 写了 A、update 读 B，这就是根因。
"""
import json, os, sys, time
ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0, os.path.join(ROOT, "scripts", "diag"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import poc_cdp

JS = r"""
(() => {
  const c=window.__l2CoreRef();
  const idx=c.getParameterIndex('MoveCamera');
  const p=c._model.parameters;
  const out={idx};
  function read(){ return {
    api:+c.getParameterValueByIndex(idx).toFixed(3),
    arr:+p.values[idx].toFixed(3),
    v632:(function(){const v=c.getDrawableVertexPositions(632);return [+v[0].toFixed(3),+v[1].toFixed(3)]})()
  };}
  out.before=read();
  c.setParameterValueByIndex(idx, 1);
  out.afterSet=read();
  c.update();
  out.afterUpdate=read();
  // 直接写内部数组再试
  p.values[idx]=1;
  c.update();
  out.afterDirectArr=read();
  return JSON.stringify(out);
})()
"""


def main():
    pg = poc_cdp.open_poc_page("http://127.0.0.1:8778/gallery_v2/?ship=ougen_8", win=(1200,900), tag="valarr")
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
        print(json.dumps(json.loads(pg.ev(JS)), ensure_ascii=False, indent=2))
    finally:
        pg.close()

if __name__ == "__main__": main()
# -*- coding: utf-8 -*-
"""最终根因定位：对比页面 core 与 PoC core 的 _model 参数名表。

同一个 moc3 / 同一个 core 二进制，但：
  页面: getParameterId(63).getString().s === ''
  PoC : getParameterId(63).getString().s === 'MoveCamera'

读两边 core._model.parameters 的原始结构，看参数名到底存在哪里、为什么不同。
"""
import json
import os
import sys
import time

ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0, os.path.join(ROOT, "scripts", "diag"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.stdout.reconfigure(encoding="utf-8")

import poc_cdp

PROBE = r"""
(() => {
  const getCore = %s;
  const c = getCore();
  if (!c) return JSON.stringify({err:'NO_CORE'});
  const m = c._model;
  const out = {hasModel:!!m};
  if (m && m.parameters) {
    const p = m.parameters;
    out.keys = Object.keys(p).slice(0,20);
    out.count = p.count;
    // 试几种常见名字存储
    for (const k of ['ids','names','parameterIds']) {
      const arr = p[k];
      if (arr && arr.length) {
        let vals=[];
        for (let i=60;i<Math.min(66,arr.length);i++) {
          const a=arr[i];
          try { vals.push(typeof a==='string'?a:(a&&a.getString?a.getString().s:String(a))); }
          catch(e){ vals.push('ERR'); }
        }
        out[k]=vals;
      }
    }
  }
  // getParameterId 两种读法
  try { out.gpi63a = c.getParameterId(63).getString().s; } catch(e){ out.gpi63a='ERR '+String(e); }
  try { out.gpi63b = String(c.getParameterId(63)); } catch(e){ out.gpi63b='ERR '+String(e); }
  return JSON.stringify(out);
})()
"""

PAGE_CORE = "(() => window.__l2CoreRef())"
POC_CORE = "(() => window.__pocCore())"


def probe(pg, core_expr, tag):
    print("--- %s ---" % tag)
    raw = pg.ev(PROBE % core_expr)
    try:
        print(json.dumps(json.loads(raw), ensure_ascii=False, indent=2))
    except Exception:
        print(raw)


def main():
    # 页面
    pg = poc_cdp.open_poc_page("http://127.0.0.1:8778/gallery_v2/?ship=ougen_8", win=(1200,900), tag="pn")
    try:
        for i in range(90):
            time.sleep(1.0)
            if pg.ev("String(typeof window.__l2Rows)")=="function": break
        pg.ev("(()=>{const t=document.getElementById('mTabs');const e=t&&Array.from(t.children).find(c=>c.dataset.k==='live2d');if(e)e.click();return 1})()")
        for i in range(60):
            time.sleep(1.0)
            if pg.ev("(typeof window.__l2CoreRef==='function'&&!!window.__l2CoreRef())?'y':'n'")=="y": break
        probe(pg, PAGE_CORE, "PAGE")
    finally:
        pg.close()

    # PoC
    pg = poc_cdp.open_poc_page("http://127.0.0.1:5199/", win=(1200,900), tag="po")
    try:
        time.sleep(6)
        pg.ev("String(window.__pocGoto('ougen_8'))")
        for i in range(40):
            time.sleep(0.6)
            d=pg.ev("JSON.stringify(window.__pocDiag())")
            if d and '"state":"loaded"' in d and 'ougen_8' in d: break
        probe(pg, POC_CORE, "POC")
    finally:
        pg.close()


if __name__ == "__main__":
    main()
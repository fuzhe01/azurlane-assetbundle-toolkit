# -*- coding: utf-8 -*-
"""深挖：页面 core 为何不响应 MoveCamera —— 对比两边 _model 的 keyform 数据。

已排除：core 二进制 / moc3 / 参数名 / 参数值 / 写入时机 / update 实现。
本脚本直接对比两边 `_model.parameters` 与 `_model.drawables` 的**内部数组内容**，
找那个让顶点不动的差异点。
"""
import json, os, sys, time
ROOT=r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0,os.path.join(ROOT,"scripts","diag")); sys.path.insert(0,os.path.join(ROOT,"scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import poc_cdp

PROBE = r"""
(() => {
  const c = %s;
  if (!c) return JSON.stringify({err:'NO_CORE'});
  const m = c._model;
  if (!m) return JSON.stringify({err:'NO_MODEL'});
  const out = {keys:Object.keys(m)};
  // parameters 内部
  const p = m.parameters;
  out.paramKeys = p ? Object.keys(p) : null;
  if (p) {
    out.paramCount = p.count;
    // keyCounts / keyValues 是关键：keyform 绑定数量
    out.keyCounts63 = p.keyCounts ? (Array.isArray(p.keyCounts)?p.keyCounts[63]:p.keyCounts[63]) : null;
    out.hasKeyCounts = !!p.keyCounts;
    out.hasKeyValues = !!p.keyValues;
    out.hasRepeats = !!p.repeats;
  }
  // drawables 内部
  const d = m.drawables;
  out.drawKeys = d ? Object.keys(d) : null;
  // canvasinfo
  out.canvas = m.canvasinfo ? Object.keys(m.canvasinfo) : null;
  // 版本
  out.mocVersion = c.getMocVersion ? c.getMocVersion() : null;
  return JSON.stringify(out);
})()
"""

def run(pg, expr, tag):
    print("---",tag,"---")
    raw=pg.ev(PROBE % expr)
    try:
        j=json.loads(raw)
        print(json.dumps(j,ensure_ascii=False,indent=1)[:2000])
    except Exception:
        print(raw[:500])

def main():
    # 页面
    pg=poc_cdp.open_poc_page("http://127.0.0.1:8778/gallery_v2/?ship=ougen_8",win=(1200,900),tag="d1")
    try:
        for i in range(60):
            time.sleep(1)
            if pg.ev("String(typeof window.__l2Rows)")=="function": break
        pg.ev("(()=>{const t=document.getElementById('mTabs');const e=t&&Array.from(t.children).find(c=>c.dataset.k==='live2d');if(e)e.click();return 1})()")
        for i in range(40):
            time.sleep(1)
            if pg.ev("(typeof window.__l2CoreRef==='function'&&!!window.__l2CoreRef())?'y':'n'")=="y": break
        run(pg,"window.__l2CoreRef()","PAGE")
    finally: pg.close()

    # PoC
    pg=poc_cdp.open_poc_page("http://127.0.0.1:5199/",win=(1200,900),tag="d2")
    try:
        time.sleep(6)
        pg.ev("String(window.__pocGoto('ougen_8'))")
        for i in range(40):
            time.sleep(0.6)
            d=pg.ev("JSON.stringify(window.__pocDiag())")
            if d and "ougen_8" in d and "\"state\":\"loaded\"" in d: break
        run(pg,"window.__pocCore()","POC")
    finally: pg.close()

if __name__=="__main__": main()
# -*- coding: utf-8 -*-
"""ougen_8 分屏线：真实页面 split 路径诊断（改配置前/后对照）。

走真实 UI：打开 ougen_8 → live2d 标签 → idle8（或页面默认），
读 `__l2SplitDbg(cy)`（分屏线专用路径每一环的中间值），
再实测拖一次，看参数是否变化。

用法：py -3 scripts/diag/verify_ougen8_split.py [--tag before|after]
"""
import argparse
import json
import os
import sys
import time

ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0, os.path.join(ROOT, "scripts", "diag"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.stdout.reconfigure(encoding="utf-8")

import poc_cdp

BASE = "http://127.0.0.1:8778/gallery_v2"


def ev(pg, expr):
    return pg.ev(expr)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="before")
    ap.add_argument("--ship", default="ougen_8")
    ap.add_argument("--clip", default="")
    a = ap.parse_args()

    url = "%s/?ship=%s" % (BASE, a.ship)
    pg = poc_cdp.open_poc_page(url, win=(1200, 900), tag="osp" + a.tag[:2])
    try:
        ready = False
        for i in range(90):
            time.sleep(1.0)
            if ev(pg, "String(typeof window.__l2Rows)") == "function":
                ready = True
                print("page ready t=%ds" % (i + 1))
                break
        if not ready:
            print("!! 页面未就绪")
            return 2

        # 切 live2d 标签
        print("tab =>", ev(pg, r"""(() => {
          const tabs = document.getElementById('mTabs');
          if (!tabs) return 'no tabs';
          const el = Array.from(tabs.children).find(c => c.dataset.k === 'live2d');
          if (!el) return 'no live2d tab';
          if (el.classList.contains('dis')) return 'disabled';
          el.click(); return 'clicked';
        })()"""))

        for i in range(60):
            time.sleep(1.0)
            ok = ev(pg, "(typeof window.__l2CoreRef==='function' && !!window.__l2CoreRef() && typeof window.__l2SplitDbg==='function')?'y':'n'")
            if ok == "y":
                print("core+split ready t=%ds" % (i + 1))
                break

        # 若指定 clip，用产品入口播
        if a.clip:
            print("play =>", ev(pg, "(typeof window.__l2play==='function')?String(window.__l2play(%s)):'no __l2play'" % json.dumps(a.clip)))
            time.sleep(2.0)

        # split 路径诊断（在画布中线 y 处）
        cv = json.loads(ev(pg, r"""(() => {
          const w = document.getElementById('l2wrap');
          const r = w ? w.getBoundingClientRect() : {left:0,top:0,width:0,height:0};
          return JSON.stringify({left:r.left, top:r.top, w:r.width, h:r.height});
        })()"""))
        print("wrap =", cv)
        cy = int(cv["top"] + cv["h"] / 2) if cv["h"] else 400
        dbg = ev(pg, "(typeof window.__l2SplitDbg==='function')?window.__l2SplitDbg(%d):'no fn'" % cy)
        print()
        print("=== __l2SplitDbg(cy=%d) ===" % cy)
        print(dbg)

        # 当前参数值
        for pid in ("Param373", "MoveCamera"):
            v = ev(pg, r"""(() => {
              try { const c=window.__l2CoreRef(); const i=c.getParameterIndex(%s);
                    return i<0?'NO_IDX':String(c.getParameterValueByIndex(i)); }
              catch(e){ return 'ERR '+String(e); }
            })()""" % json.dumps(pid))
            print("  %s = %s" % (pid, v))

        # 实测拖动：从线位置命中，拖一段
        cfg = ev(pg, "(typeof window.splitCfg==='function')?JSON.stringify(window.splitCfg()):'no splitCfg'")
        print()
        print("splitCfg出口 =>", cfg)

        out = os.path.join(ROOT, ".diag", "ougen8_split_%s.json" % a.tag)
        with open(out, "w", encoding="utf-8") as f:
            json.dump({"tag": a.tag, "wrap": cv, "cy": cy, "dbg": dbg,
                       "cfg": cfg}, f, ensure_ascii=False, indent=2)
        print("written:", out)
    finally:
        pg.close()


if __name__ == "__main__":
    main()
# -*- coding: utf-8 -*-
"""诊断 boot.js 为什么没切到 ougen_8。"""
import os, sys, time, json
ROOT=r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0,os.path.join(ROOT,"scripts","diag")); sys.path.insert(0,os.path.join(ROOT,"scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import poc_cdp
URL="http://127.0.0.1:8778/gallery_v2/vendor/cubismfw/viewer.html?model=ougen_8&clip=idle8"

def main():
    pg=poc_cdp.open_poc_page(URL,win=(1200,900),tag="bd")
    try:
        for i in range(30):
            time.sleep(0.5)
            print("t=%.1f" % ((i+1)*0.5), pg.ev("""(() => {
              const out={};
              out.ready = typeof window.__L2D_READY==='undefined'?'undef':String(window.__L2D_READY);
              out.goto = typeof window.__pocGoto;
              out.step = typeof window.__pocStepDraw;
              out.model = window.__L2D_MODEL;
              out.res = window.__L2D_RES_ROOT;
              try{ const d=window.__pocDiag(); out.diagModel=d.model; out.state=d.state; }catch(e){}
              return JSON.stringify(out);
            })()"""))
    finally: pg.close()
if __name__=="__main__": main()
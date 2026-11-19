# -*- coding: utf-8 -*-
"""切 Param162 前的前置验证：它能否被 split 路径定位（la≠lb、mask有效、sx在画布内）。

Param373 能拖是因为：
  splitMaskOf('Param373')=633（fan-in 最大），la≠lb，sx 随参数变化。
Param162 要能拖，必须同样满足。

方法：临时改 window 配置（不改文件），调用 splitDbg，看 la/lb/sx/mask。
但 splitCfg 读的是闭包 COSTUME_DRAG，改不到 ⇒ 只能先改文件再验证。
所以本脚本在改文件后运行。
"""
import os, sys, time
ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0, os.path.join(ROOT, "scripts", "diag"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import poc_cdp

BASE = "http://127.0.0.1:8778/gallery_v2"

def main():
    pg = poc_cdp.open_poc_page(BASE + "/?ship=ougen_8", win=(1400,1000), tag="v162")
    try:
        for i in range(90):
            time.sleep(1.0)
            if pg.ev("String(typeof window.__l2Rows)")=="function": break
        pg.ev("(()=>{const t=document.getElementById('mTabs');const e=t&&Array.from(t.children).find(c=>c.dataset.k==='live2d');if(e)e.click();return 1})()")
        for i in range(60):
            time.sleep(1.0)
            if pg.ev("(typeof window.__l2CoreRef==='function'&&!!window.__l2CoreRef()&&typeof window.__l2SplitDbg==='function')?'y':'n'")=="y": break
        pg.ev("(typeof window.__l2play==='function')?window.__l2play('idle8'):0")
        time.sleep(2.0)
        # 设不同 Param162 值，看 line 位置
        for v in (-30,0,30):
            pg.ev("(()=>{window.__l2DragTarget=window.__l2DragTarget||Object.create(null);window.__l2DragTarget['Param162']=%s;return 1})()" % v)
            time.sleep(0.7)
            wrap = pg.ev("(()=>{const r=document.getElementById('l2wrap').getBoundingClientRect();return JSON.stringify({x:r.left,y:r.top,w:r.width,h:r.height})})()")
            import json
            w=json.loads(wrap)
            cy=int(w['y']+w['h']/2)
            dbg=pg.ev("JSON.stringify(window.__l2SplitDbg(%d))"%cy)
            print("Param162=%s:"%v, dbg)
    finally:
        pg.close()

if __name__=="__main__": main()
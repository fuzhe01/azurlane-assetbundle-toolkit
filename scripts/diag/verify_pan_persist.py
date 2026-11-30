# -*- coding: utf-8 -*-
"""验证 582 轮用户原话：「通过拖动画面可以把右侧画面移动过来，
但松开拖动后右侧画面又被隐藏」。

判据：
  ① Ctrl+拖动（pan）后，画面位置 ox 是否**保持**
  ② 平移后右侧画面能否进入视口并停留
  ③ 松手后 ox 是否被 refit/reset 归零
"""
import base64, json, os, sys, time
ROOT=r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0,os.path.join(ROOT,"scripts","diag")); sys.path.insert(0,os.path.join(ROOT,"scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import poc_cdp
OUT=os.path.join(ROOT,".diag","pan_test"); os.makedirs(OUT,exist_ok=True)

def main():
    pg=poc_cdp.open_poc_page("http://127.0.0.1:8778/gallery_v2/?ship=ougen_8",win=(1400,1000),tag="pn")
    try:
        for i in range(60):
            time.sleep(1)
            if pg.ev("String(typeof window.__l2Rows)")=="function": break
        pg.ev("(()=>{const t=document.getElementById('mTabs');const e=t&&Array.from(t.children).find(c=>c.dataset.k==='live2d');if(e)e.click();return 1})()")
        for i in range(60):
            time.sleep(1)
            if pg.ev("(typeof window.__l2CoreRef==='function'&&!!window.__l2CoreRef())?'y':'n'")=="y": break
        pg.ev("(typeof window.__l2play==='function')?window.__l2play('idle8'):0")
        time.sleep(3)

        def pos():
            return pg.ev("(()=>{try{const m=window.__l2ModelRef();return JSON.stringify({x:Math.round(m.x),y:Math.round(m.y),s:+m.scale.x.toFixed(4)});}catch(e){return '?'}})()")

        print("初始:",pos())
        w=json.loads(pg.ev("(()=>{const r=document.getElementById('l2wrap').getBoundingClientRect();return JSON.stringify({x:r.left,y:r.top,w:r.width,h:r.height})})()"))
        cx=int(w["x"]+w["w"]*0.5); cy=int(w["y"]+w["h"]*0.5)

        # Ctrl+拖动（pan）
        mods=8  # Ctrl
        pg.cmd("Input.dispatchMouseEvent",{"type":"mousePressed","x":cx,"y":cy,"button":"left","buttons":1,"clickCount":1,"modifiers":mods})
        time.sleep(0.15)
        for k in range(1,21):
            dx=-int(400*k/20)
            pg.cmd("Input.dispatchMouseEvent",{"type":"mouseMoved","x":cx+dx,"y":cy,"button":"left","buttons":1,"modifiers":mods})
            time.sleep(0.03)
        print("拖动中:",pos())
        pg.cmd("Input.dispatchMouseEvent",{"type":"mouseReleased","x":cx-400,"y":cy,"button":"left","buttons":0,"clickCount":1,"modifiers":mods})
        time.sleep(0.3)
        print("松手0.3s:",pos())
        time.sleep(2.0)
        print("松手2.3s:",pos())

        # 截图
        raw=pg.cmd("Page.captureScreenshot",{"format":"png"})
        p=os.path.join(OUT,"after_pan.png")
        open(p,"wb").write(base64.b64decode(raw["data"]))
        print("shot:",p)
        # 再等更久看是否被重置
        time.sleep(3)
        print("松手5.3s:",pos())
    finally: pg.close()

if __name__=="__main__": main()
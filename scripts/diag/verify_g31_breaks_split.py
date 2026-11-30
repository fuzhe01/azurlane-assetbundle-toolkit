# -*- coding: utf-8 -*-
"""验证 73cc6bd（G-31 修复）是否破坏了 Param373 的拖动。

该修复让 ignore_action=1 + mode=1 + start_value!=0 的行每帧重写 start_value。
Param373 真源 = ignore_action:1, mode:1, start_value:-30 ⇒ 命中此条件。

判据：
  ① 关掉该机制（__l2NoIARepeat=1）时，拖动能否保持
  ② 开着时，拖动是否被拉回 -30
  ③ 检查页面里 Param373 是否真的被这个机制接管
"""
import json, os, sys, time
ROOT=r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0,os.path.join(ROOT,"scripts","diag")); sys.path.insert(0,os.path.join(ROOT,"scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import poc_cdp

def state(pg):
    return pg.ev(r"""(()=>{const c=window.__l2CoreRef();const i=c.getParameterIndex('Param373');
      return i<0?'NO_IDX':JSON.stringify({v:+c.getParameterValueByIndex(i).toFixed(2),
        tgt:(window.__l2DragTarget||{})['Param373']});})()""")

def main():
    pg=poc_cdp.open_poc_page("http://127.0.0.1:8778/gallery_v2/?ship=ougen_8",win=(1400,1000),tag="ia")
    try:
        for i in range(60):
            time.sleep(1)
            if pg.ev("String(typeof window.__l2Rows)")=="function": break
        pg.ev("(()=>{const t=document.getElementById('mTabs');const e=t&&Array.from(t.children).find(c=>c.dataset.k==='live2d');if(e)e.click();return 1})()")
        for i in range(60):
            time.sleep(1)
            if pg.ev("(()=>{try{const c=window.__l2CoreRef&&window.__l2CoreRef();return c?String(c.getParameterCount()):'0'}catch(e){return '0'}})()")=="582": break
        pg.ev("(typeof window.__l2play==='function')?window.__l2play('idle8'):0")
        time.sleep(2)

        print("=== 默认（G-31 机制开启）===")
        print("  init:",state(pg))
        pg.ev("(()=>{window.__l2DragTarget=window.__l2DragTarget||Object.create(null);window.__l2DragTarget['Param373']=10;return 1})()")
        for t in (0.3,1.0,2.0,3.0):
            time.sleep(t if t==0.3 else 0.7)
            print("  +%.1fs:"%t,state(pg))

        print("\n=== 关掉 G-31（__l2NoIARepeat=1）===")
        pg.ev("window.__l2NoIARepeat=1;'set'")
        time.sleep(0.5)
        pg.ev("(()=>{delete window.__l2DragTarget['Param373'];return 1})()")
        time.sleep(0.8)
        print("  reset:",state(pg))
        pg.ev("(()=>{window.__l2DragTarget['Param373']=10;return 1})()")
        for t in (0.3,1.0,2.0,3.0):
            time.sleep(t if t==0.3 else 0.7)
            print("  +%.1fs:"%t,state(pg))
    finally: pg.close()

if __name__=="__main__": main()
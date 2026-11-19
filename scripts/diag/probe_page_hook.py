# -*- coding: utf-8 -*-
"""页面实验：beforeModelUpdate 注入 + 停 motion，看 MoveCamera 能否驱动 632。

对照 PoC 的 freeze+pin（已证实能驱动）。
页面没有 freeze，用两步模拟：
  ① 停 motionManager（不再写动作曲线）
  ② 在 beforeModelUpdate 里写 MoveCamera
"""
import json, os, sys, time
ROOT=r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0,os.path.join(ROOT,"scripts","diag")); sys.path.insert(0,os.path.join(ROOT,"scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import poc_cdp

JS = r"""
(() => {
  const c=window.__l2CoreRef();
  const im=window.__l2ModelRef().internalModel;
  const m=c._model, p=m.parameters;
  let idx=-1;
  for(let i=0;i<p.count;i++){ try{ if(p.ids[i]==='MoveCamera'){idx=i;break;} }catch(e){} }
  const out={idx};

  // ① 停 motion（真正停掉，不再每帧写曲线）
  try{ im.motionManager.stopAllMotions(); out.motionsStopped=true; }catch(e){ out.motionErr=String(e); }

  // ② 装 beforeModelUpdate hook
  if(!im.__mcHook){
    im.__mcHook=true;
    im.__mcVal=0;
    im.on('beforeModelUpdate',()=>{
      try{ p.values[im.__mcIdx]=im.__mcVal; }catch(e){}
    });
    im.__mcIdx=idx;
  }
  function v632(){ const v=m.drawables.vertexPositions[632]; return v?[+v[0].toFixed(3),+v[1].toFixed(3)]:null; }

  im.__mcVal=-1; out.set_minus=-1;
  return JSON.stringify(out);
})()
"""

def main():
    pg=poc_cdp.open_poc_page("http://127.0.0.1:8778/gallery_v2/?ship=ougen_8",win=(1200,900),tag="hook")
    try:
        for i in range(60):
            time.sleep(1)
            if pg.ev("String(typeof window.__l2Rows)")=="function": break
        pg.ev("(()=>{const t=document.getElementById('mTabs');const e=t&&Array.from(t.children).find(c=>c.dataset.k==='live2d');if(e)e.click();return 1})()")
        for i in range(60):
            time.sleep(1)
            if pg.ev("(()=>{try{const c=window.__l2CoreRef&&window.__l2CoreRef();return c?String(c.getParameterCount()):'0'}catch(e){return '0'}})()")=="582": break
        print("install:",pg.ev(JS))
        time.sleep(1.0)
        for v in (-1,0,1):
            pg.ev("(()=>{const im=window.__l2ModelRef().internalModel;im.__mcVal=%s;return 1})()"%v)
            time.sleep(0.6)
            st=pg.ev("(()=>{const c=window.__l2CoreRef();const p=c._model.drawables.vertexPositions[632];return [+p[0].toFixed(2),+p[1].toFixed(2)].join(',')})()")
            pv=pg.ev("(()=>{const c=window.__l2CoreRef();const p=c._model.parameters;let i=-1;for(let k=0;k<p.count;k++)if(p.ids[k]==='MoveCamera'){i=k;break;}return String(+p.values[i].toFixed(2))})()")
            print("pin=%s param=%s v632=%s"%(v,pv,st))
    finally: pg.close()

if __name__=="__main__": main()
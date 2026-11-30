# -*- coding: utf-8 -*-
"""632/633/816/817 到底是什么？—— 分屏线的物质实体。

查：
  1. 它们的顶点坐标范围（在画布哪个位置）
  2. 所属部件（parentPartIndices）
  3. Param373 变化时它们的完整顶点轨迹（不只是 x）
  4. 它们是不是「右侧画面的容器」
"""
import json, os, sys, time
ROOT=r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0,os.path.join(ROOT,"scripts","diag")); sys.path.insert(0,os.path.join(ROOT,"scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import poc_cdp

JS = r"""
(() => {
  const c=%s;
  const m=c._model, d=m.drawables, p=m.parameters;
  let idx=-1;
  for(let i=0;i<p.count;i++){ try{ if(p.ids[i]==='Param373'){idx=i;break;} }catch(e){} }
  const out={idx, targets:{}};
  const TS=[632,633,816,817];
  function snap(){
    m.update();
    const o={};
    for(const i of TS){
      const v=d.vertexPositions[i];
      o[i]= v? Array.from(v).map(x=>+x.toFixed(3)) : null;
    }
    return o;
  }
  // 部件名
  out.partNames={};
  try{
    for(const i of TS){
      const pi=d.parentPartIndices[i];
      out.partNames[i]={parentPart:pi, partId:(m.parts&&m.parts.ids)?m.parts.ids[pi]:null};
    }
  }catch(e){ out.partErr=String(e); }
  // 名称
  out.drawIds={};
  try{ for(const i of TS) out.drawIds[i]=d.ids[i]; }catch(e){}

  const orig=p.values[idx];
  p.values[idx]=0;  out.v0=snap();
  p.values[idx]=10; out.v10=snap();
  p.values[idx]=20; out.v20=snap();
  p.values[idx]=orig;
  // 画布尺寸
  out.canvas={w:m.canvasinfo.CanvasWidth/ (m.canvasinfo.PixelsPerUnit||1),
              h:m.canvasinfo.CanvasHeight/(m.canvasinfo.PixelsPerUnit||1)};
  return JSON.stringify(out);
})()
"""

def main():
    pg=poc_cdp.open_poc_page("http://127.0.0.1:5199/",win=(1200,900),tag="ent")
    try:
        time.sleep(6)
        pg.ev("String(window.__pocGoto('ougen_8'))")
        for i in range(40):
            time.sleep(0.6)
            d=pg.ev("JSON.stringify(window.__pocDiag())")
            if d and "ougen_8" in d and "\"state\":\"loaded\"" in d: break
        j=json.loads(pg.ev(JS % "window.__pocCore()"))
        print("canvas:",j.get("canvas"))
        print("partNames:",json.dumps(j.get("partNames"),ensure_ascii=False))
        print("drawIds:",json.dumps(j.get("drawIds"),ensure_ascii=False))
        for tag in ("v0","v10","v20"):
            print("\n--- %s ---"%tag)
            for k,v in (j.get(tag) or {}).items():
                print("  idx=%s %s"%(k,v))
    finally: pg.close()

if __name__=="__main__": main()
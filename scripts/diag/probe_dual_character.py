# -*- coding: utf-8 -*-
"""ougen_8 是否含「第二套角色部件」—— 双视角的物质基础。

用户描述：分屏线右拖时右侧角色头部始终在画面中 ⇒ 右侧是独立取景。
Live2D 里实现独立取景 = 场景里有**两份角色内容**，各被不同遮罩裁切。

本脚本统计：
  1. 全部 drawable 的顶点数分布、是否成对（重复内容）
  2. 遮罩关系（maskCounts / masks）：哪些件被哪些遮罩切
  3. 找出"被 633 遮罩"和"不被遮罩"的两组，看是否各含一套角色
"""
import json, os, sys, time
ROOT=r"D:\azurlane-assetbundle-toolkit"
sys.path.insert(0,os.path.join(ROOT,"scripts","diag")); sys.path.insert(0,os.path.join(ROOT,"scripts"))
sys.stdout.reconfigure(encoding="utf-8")
import poc_cdp

JS = r"""
(() => {
  const c=window.__pocCore();
  if(!c) return JSON.stringify({err:'NO_CORE'});
  const m=c._model, d=m.drawables;
  const n=d.count;
  const out={count:n};
  // 遮罩统计
  const maskedBy={};   // maskIdx -> [被它切的件]
  const unmasked=[];
  for(let i=0;i<n;i++){
    const mc=(d.maskCounts&&d.maskCounts[i])||0;
    if(mc===0){ unmasked.push(i); continue; }
    const arr=d.masks[i];
    for(let k=0;k<mc;k++){
      const mi=arr[k];
      (maskedBy[mi]=maskedBy[mi]||[]).push(i);
    }
  }
  out.unmaskedCount=unmasked.length;
  out.maskGroups=Object.keys(maskedBy).map(k=>({mask:+k, n:maskedBy[k].length})).sort((a,b)=>b.n-a.n).slice(0,10);

  // 633 遮罩了哪些件、这些件的顶点数分布
  if(maskedBy[633]) out.mask633_count = maskedBy[633].length;

  // 检查是否有"两套同构件"：按 vertexCount + 大致位置分组
  // 简化：统计每个件的顶点数与中心 x
  const groups={};
  for(let i=0;i<n;i++){
    const v=d.vertexPositions[i];
    if(!v||v.length<2) continue;
    let sx=0,cnt=0;
    for(let k=0;k+1<v.length;k+=2){ sx+=v[k]; cnt++; }
    const cx=sx/cnt;
    const key=v.length;   // 顶点数作为形状指纹
    (groups[key]=groups[key]||[]).push(+cx.toFixed(1));
  }
  // 顶点数相同且中心 x 接近的成对件
  out.twinCandidates=Object.keys(groups)
    .filter(k=>groups[k].length>=4)
    .map(k=>({vc:+k, n:groups[k].length, sampleX:groups[k].slice(0,8)}))
    .slice(0,10);
  return JSON.stringify(out);
})()
"""

def main():
    pg=poc_cdp.open_poc_page("http://127.0.0.1:5199/",win=(1200,900),tag="mask")
    try:
        time.sleep(6)
        pg.ev("String(window.__pocGoto('ougen_8'))")
        for i in range(40):
            time.sleep(0.6)
            d=pg.ev("JSON.stringify(window.__pocDiag())")
            if d and "ougen_8" in d and "\"state\":\"loaded\"" in d: break
        print(json.dumps(json.loads(pg.ev(JS)),ensure_ascii=False,indent=1))
    finally: pg.close()

if __name__=="__main__": main()
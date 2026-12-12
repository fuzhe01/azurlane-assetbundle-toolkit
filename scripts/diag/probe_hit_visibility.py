#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""probe_hit_visibility.py — 只读对比：几何命中 vs 几何命中+drawable 可见性过滤

## 背景
`Live2dChar.GetDragPart()`（C# @RVA 0x3B83482）反汇编结论：
「射线检测命中的 drawable 名字 → DragParts.IndexOf(name) → 取 max(index+1)」
⇒ 游戏侧拿到的是**当前可见的那一张**，不是几何位置上的那个。

我们 `__L2_LOCALHITALL` 按几何命中返回区名 ⇒ 符纸三张共用位置时取到 TouchDrag6
（focus=false）⇒ 真源重播条件不成立。

## 本探针（只读）
对每个模型：
  ① 全画布扫一遍，收集「几何命中的区名」集合 A
  ② 对 A 里每个名字，查它的 drawable 是否可见（getDrawableDynamicFlagIsVisible）
  ③ 收集「几何命中且可见」的集合 B
  ④ 打印 A、B 的差集（= 可见性过滤会去掉哪些）
  ⑤ 特别标出 feiteliekaer_4 的 TouchDrag6/7/8

## 判据（只读，不改代码）
若 B ⊂ A 且 feiteliekaer_4 下 TouchDrag6 在 A 但不在 B、TouchDrag8 在 B
⇒ 证明「可见性过滤」能得到正确的区名。
"""
import json
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag')
sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

CUT = r"""(function(){var tl=document.getElementById('mTabs');if(!tl)return 'NO';
for(var i=0;i<tl.children.length;i++){var c=tl.children[i];
if(c.dataset&&c.dataset.k==='live2d'&&!c.classList.contains('dis')){
if(c.classList.contains('on'))return 'A';c.click();return 'OK';}}return 'NO_TAB';})()"""

SCAN = r"""(function(){
  var m=window.__l2ModelRef&&window.__l2ModelRef(); if(!m) return JSON.stringify({err:'NO_MODEL'});
  var im=m.internalModel, core=im.coreModel;
  var wrap=document.getElementById('l2wrap');
  var r=wrap.getBoundingClientRect();
  var f=window.__L2_LOCALHITALL;
  if(typeof f!=='function') return JSON.stringify({err:'NO_LOCALHITALL'});
  var hitNames={};
  for(var iy=0;iy<=60;iy++) for(var ix=0;ix<=90;ix++){
    var cx=r.left+r.width*ix/90, cy=r.top+r.height*iy/60;
    var h=null; try{ h=f(cx,cy); }catch(e){ continue; }
    if(h&&h.length) for(var k=0;k<h.length;k++){ if(h[k]) hitNames[h[k]]=1; }
  }
  var A=Object.keys(hitNames);
  /* 对每个命中名字查 drawable 可见性 */
  var vis={}, B=[], hidden=[];
  for(var j=0;j<A.length;j++){
    var nm=A[j], ok=null;
    try{
      var di=(typeof core.getDrawableIndex==='function')? core.getDrawableIndex(nm) : -1;
      if(di>=0 && typeof core.getDrawableDynamicFlagIsVisible==='function'){
        ok=!!core.getDrawableDynamicFlagIsVisible(di);
      }
    }catch(e){}
    vis[nm]=ok;
    if(ok===true) B.push(nm);
    else if(ok===false) hidden.push(nm);
  }
  return JSON.stringify({group:(im.motionManager.state||{}).currentGroup,
    A:A, B:B, hidden:hidden, unknown:A.filter(function(n){return vis[n]===null;}),
    vis:vis});
})()"""


def run(model, wait=10, idle_group=None):
    pg = cdp_helper.open_page(f'http://127.0.0.1:8777/gallery_v2/index.html?ship={model}',
                              win=(1400, 900), tag='hv')
    try:
        time.sleep(13)
        for _ in range(30):
            if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
                break
            time.sleep(0.5)
        time.sleep(wait)
        if idle_group:
            # 等入场播完再播目标待机组（符纸区只在 idle21 下进入画布）
            pg.ev(r"""(function(){
              var m=window.__l2ModelRef&&window.__l2ModelRef(); if(!m) return 0;
              var mm=m.internalModel.motionManager;
              var n=0;
              var iv=setInterval(function(){
                n++;
                var cg=String((mm.state||{}).currentGroup||'');
                if(n>3 && (/^idle/i.test(cg)||/login|home|main/i.test(cg))){
                  try{ window.__l2play(%r); }catch(e){}
                  clearInterval(iv);
                }
                if(n>40) clearInterval(iv);
              },500);
              return 1;})()""" % idle_group)
            time.sleep(6)
        raw = pg.ev(SCAN)
        if isinstance(raw, str):
            try:
                return json.loads(raw)
            except Exception:
                return {'err': 'parse', 'raw': raw[:200]}
        return raw
    finally:
        try:
            cdp_helper.release_page(pg)
        except Exception:
            pass


def main():
    models = sys.argv[1:] or ['feiteliekaer_4', 'aerbien_3', 'wuzang_3']
    for mk in models:
        d = run(mk, idle_group=('idle21' if mk == 'feiteliekaer_4' else None))
        if not isinstance(d, dict) or d.get('err'):
            print(f'{mk}: {d}')
            continue
        A, B, hidden = d.get('A') or [], d.get('B') or [], d.get('hidden') or []
        print(f'\n=== {mk} (group={d.get("group")}) ===')
        print(f'  几何命中 A={len(A)}  可见 B={len(B)}  被过滤={len(hidden)}  未知={len(d.get("unknown") or [])}')
        if hidden:
            print(f'  被过滤的区名: {hidden[:12]}')
        if mk == 'feiteliekaer_4':
            for n in ('TouchDrag6', 'TouchDrag7', 'TouchDrag8'):
                inA = n in A
                inB = n in B
                v = (d.get('vis') or {}).get(n)
                print(f'  ★ {n}: 几何命中={inA} 可见={v} 过滤后保留={inB}')
    return 0


if __name__ == '__main__':
    sys.exit(main())

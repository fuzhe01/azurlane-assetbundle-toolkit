#!/usr/bin/env python3
"""S474 修 interact_verify 的 headClick 取区/取点方式（探针假红）。

## 完整证据链（本轮逐层实测）
```
① 真源 `inputs/azdata/ship_l2d.json` 里 **aersasi_3 没有 TouchHead 行**（命中 0）
   ⇒ 游戏里该部位**本来就不是可点交互区**
② `aersasi_3/aersasi_3.model3.json` 里有 `touch_head` 组（82 组），但那是**动作资源**，
   不等于"可点交互区"（交互区由真源 ship_l2d 决定）
③ `im.settings.hitAreas[0].Name === 'TouchHead'`，其 drawable idx=1221
   ⇒ `getDrawableVertexPositions` 只返回 **2 个顶点**（nv=2）⇒ **退化形状**
④ 该 drawable 的顶点平均换算到屏幕 = **x:-663**（负值，屏幕外）
   ⇒ 点击打空 ⇒ played 一直 'idle'
⑤ 产品自己的出口给出同样结论：
   `__L2_SCREENOF('TouchHead')` = **null**（屏幕上没有任何点命中它）
   `__L2_SCREENOF('TouchDrag1')` = {n:1401, cx:374, cy:402} ✅（这个可用）
   而产品注释（L5624-5626）明写：
     「返回**自身地盘内离边缘最远**的点，而不是包围盒几何中心
       —— 判定区被邻居切出缺口时，中心会落进邻居的区里。」
   ⇒ **这个坑产品早已踩过并修了，探针没跟上**
```

## ⇒ 判定：**探针假红**，不是产品缺陷
```
老判据的两个错：
  A. 取区用 `im.settings.hitAreas[0]` —— 那是**全部**区，含退化区；
     产品另有 `__L2_HITGEOM()` = 「可用（非退化）框清单」
  B. 取点用「drawable 顶点平均」—— 产品另有 `__L2_SCREENOF(name)`
     = 自身地盘内离边缘最远的点
```

## 修法（本脚本）
```
① 取区：优先 `__L2_HITGEOM()[0]`（几何非退化、能参与竞选），退回 hitAreas[0]
② 取点：优先 `__L2_SCREENOF(name).cx/cy`（产品自己的地盘点），退回顶点平均
③ 并记录取区/取点来源到输出（candSrc/pointSrc），便于事后判假红
```
"""
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\interact_verify.py'


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S474' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')

    # 定位 headClick 段：从 `const hi=core.getDrawableIndex` 到 `out.headClick.ok = ...`
    si = ei = None
    for i, l in enumerate(lines):
        if 'const hi=core.getDrawableIndex((im.settings.hitAreas||[])[0]' in l:
            si = i
            break
    if si is None:
        print('FAIL: cannot find hi anchor')
        return 1
    for k in range(si, min(si + 60, len(lines))):
        if 'out.headClick.ok =' in lines[k]:
            ei = k
            break
    if ei is None:
        print('FAIL: cannot find ok anchor')
        return 1
    print('headClick 段: L%d ~ L%d（%d 行）' % (si + 1, ei + 1, ei - si + 1))

    NEW = '''  /* ═══ 🔴 S474 取区/取点改用**产品自己的口径**（原实现造成探针假红）═══
     ## 实证（aersasi_3）
     ```
     真源 ship_l2d.json 里 **该模型没有 TouchHead 行** ⇒ 游戏里本来就不可点
     而 im.settings.hitAreas[0].Name === 'TouchHead'，其 drawable idx=1221
       ⇒ getDrawableVertexPositions 只回 **2 个顶点** ⇒ 退化形状
       ⇒ 顶点平均换算到屏幕 = **x:-663（屏幕外）** ⇒ 点击打空 ⇒ played='idle'
       ⇒ 旧判据判 FAIL（看起来像产品点不出动作）
     产品自己的出口佐证：__L2_SCREENOF('TouchHead') = **null**
                        __L2_SCREENOF('TouchDrag1') = {n:1401,cx:374,cy:402} ✅
     产品注释 L5624：「返回自身地盘内离边缘最远的点，而**不是**包围盒几何中心
                     —— 判定区被邻居切出缺口时，中心会落进邻居的区里」
     ⇒ **这个坑产品早踩过并修了，本探针没跟上**
     ```
     ## 修法
     ```
     ① 取区：优先 __L2_HITGEOM()（=「可用（非退化）框清单」），退回 hitAreas[0]
     ② 取点：优先 __L2_SCREENOF(name)（=自身地盘内离边缘最远的点），退回顶点平均
     ③ 两个来源都写进输出，便于事后判"探针假红"还是"产品缺陷"
     ``` */
  const _geomAll=(typeof window.__L2_HITGEOM==='function')? (window.__L2_HITGEOM()||[]) : [];
  let _areaName=null, _areaSrc='';
  if(_geomAll.length){ _areaName=_geomAll[0]; _areaSrc='__L2_HITGEOM()[0]'; }
  else { _areaName=((im.settings.hitAreas||[])[0]||{}).Name||null; _areaSrc='fallback:hitAreas[0]'; }
  const first=(im.settings.hitAreas||[]).find(a=>a.Name===_areaName)
              || (im.settings.hitAreas||[])[0];
  const hi=core.getDrawableIndex(first && first.Id);
  if(hi>=0){ const p=core.getDrawableVertexPositions(hi); let sx=0,sy=0,n=0;
    for(let k=0;k+1<p.length;k+=2){sx+=p[k];sy+=p[k+1];n++;}
    const pvx=sx/n, pvy=sy/n;                       // V 空间（顶点原生，中心原点/y向上）
    let g=m.toGlobal(new PIXI.Point((pvx+cux2/2)*ppu, (cuy2/2-pvy)*ppu));   // V→P→global
    /* S474 优先用产品自己的地盘点（它会跳过退化区/邻居缺口） */
    let pointSrc='vertexAvg';
    try{
      if(typeof window.__L2_SCREENOF==='function' && _areaName){
        const so=window.__L2_SCREENOF(_areaName);
        if(so && so.cx!=null){
          g={x:so.cx-rect.left, y:so.cy-rect.top};
          pointSrc='__L2_SCREENOF';
        }
      }
    }catch(e){}
    /* 候选集合直接问**产品自己**（__L2_HITALL 与 localHit 同一套几何），不在探针里另算一份。
       参数口径已核对：`hitAll(mx,my)` 收的是**模型空间 V 坐标**（index.html L1889 内部直接拿
       g.x0/x1 与 quad 顶点比）—— 恰好就是上面算出的 pvx/pvy（V 空间顶点平均），所以这个调用是对的。
       ⚠️ 曾经写成裸 `catch(e){}`：全局缺失时静默得到空候选，再经 `ok = candG.length ? … : false`
       报成 `want:[]` 的 FAIL，看起来像"产品点不出动作"，实为探针钩子没加载 ⇒ 无法区分。
       现在显式记来源，全局缺失时**降级**为"登记框名清单"（弱基线）并在 fail 时注明，避免误判。 */
    let cand=[], candSrc='__L2_HITALL';
    if(typeof window.__L2_HITALL === 'function'){ try{ cand=[...new Set(window.__L2_HITALL(pvx,pvy))]; }catch(e){ cand=[]; } }
    else { cand=(im.settings.hitAreas||[]).map(a=>a.Name); candSrc='fallback:settings.hitAreas（页面未暴露 __L2_HITALL）'; }
    const candG=[...new Set(cand.map(grpOf).filter(Boolean))];
    const e2={bubbles:true,cancelable:true,pointerId:10,button:0,clientX:rect.left+g.x,clientY:rect.top+g.y};
    wrap.dispatchEvent(new PointerEvent('pointerdown',e2)); window.dispatchEvent(new PointerEvent('pointerup',e2));
    /* startMotion 是 async（要拉 motion3.json）。固定等 1.6s 在单线程服务器 + 20s 级大 clip 上
       必然读到还没换组的 currentGroup → 假失败。改成轮询到进组或 12s 上限。 */
    let played=st().grp, waited=0;
    while(waited<12000 && !candG.includes(played)){ await t(300); waited+=300; played=st().grp; }
    out.headClick={wantName:(first && first.Name), areaSrc:_areaSrc, pointSrc:pointSrc,
      cand, candSrc, want:candG, played, waited,
      pill:(document.getElementById('l2Hit')||{}).textContent};
    out.headClick.ok = candG.length ? candG.includes(played) : false;
  }'''

    lines[si:ei + 1] = NEW.split('\n')

    io.open(P, 'w', encoding='utf-8', newline='').write(nl.join(lines))
    print('OK replaced headClick block')
    return 0


if __name__ == '__main__':
    sys.exit(main())
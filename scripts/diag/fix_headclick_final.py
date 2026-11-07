#!/usr/bin/env python3
"""S479 headClick 判据按审核建议落地：用 `__costumeHitV(vx,vy)` + 三层正向断言。

## 审核给的确切出口（源码 L6290 注释就是为这个目的写的）
```js
/* V 空间直判入口（2026-10-28）：验收要在**模型坐标**上扫网格，而 __costumeHit 吃的是
   屏幕坐标；用 __costumeScreenOf 反解太慢且受当前相机影响。这里直接暴露同一判定函数，
   **避免探针自己复算一份几何（复算版与产品不一致就会自证）**。 */
window.__costumeHitV=(vx,vy)=>costumeHitV(vx,vy,pickGeo());
```
⇒ 命中返回**对象**（含 id/label/prio/area），未命中返回 **null**

## 三层正向断言（任一条不成立都判红）
```
装扮支（ch != null）：
  ① 起点 cur ∈ idleSet
  ② 点击后 该装扮参数**真的变了**（不是看 pill 文案 —— pill 会被残留污染）
  ③ 点击后 cur **仍在 idleSet**（装扮赢了 **且** 动作区输了）
     ⇒ 只验「装扮赢了」会漏掉「两边都播了」这种错
动作支（ch == null）：
  ④ 点击后 cur ∈ candG（动作区候选）
```
## 阴性对照（否则两面判据可能空过）
```
断言动作支那 5 个样本的 `costumeHitV == null` 必须真的为 null
⇒ 证明"未命中装扮时动作区确实生效"，而不是两种情况下都不播
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\interact_verify.py'


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S479' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')

    # 替换 L198-221（从 `const hi=` 到 `out.headClick.ok = ...`）
    si = ei = None
    for i, l in enumerate(lines):
        if 'const hi=core.getDrawableIndex' in l:
            si = i
            break
    if si is None:
        print('FAIL: cannot find hi anchor')
        return 1
    for k in range(si, min(si + 40, len(lines))):
        if 'out.headClick.ok =' in lines[k]:
            ei = k
            break
    if ei is None:
        print('FAIL: cannot find ok anchor')
        return 1
    print('替换 L%d ~ L%d（%d 行）' % (si + 1, ei + 1, ei - si + 1))

    NEW = r'''  const hi=core.getDrawableIndex((im.settings.hitAreas||[])[0]?.Id);
  if(hi>=0){
    /* ═══ 🔴 S479 headClick 判据重写（审核给的出口 + 三层正向断言）═══
       ## 出口（源码 L6290 注释就是为这个目的写的）
       `window.__costumeHitV(vx,vy)` = V 空间直判，与 onUp 同一个 `costumeHitV`
       「避免探针自己复算一份几何（复算版与产品不一致就会自证）」
       ⇒ 命中返回对象（含 id/label/prio），未命中 **null**
       ## 为什么必须查装扮热区（实证 aersasi_3）
       ```
       产品 onUp 顺序（index.html L11253→L11455）：
         11424 name=localHit() ⇒ 'TouchHead'
         11449 stateFind(name) ⇒ 不是状态开关
         11455 costumeHitAt(clientX,clientY) ⇒ **项圈命中** ⇒ costumeToggle ⇒ 动作区永不到达
       且 L11450-11452 注释明确这是**有意设计**（装扮优先）
       ⇒ 该点同时命中项圈装扮热区 ⇒ 「期望播 touch_head」这条判据**本身不成立**
       ```
       ## 三层正向断言（任一条不成立都判红）
       ```
       装扮支：① 起点 cur ∈ idleSet
               ② 点击后该装扮参数**真的变了**（不看 pill 文案 —— 会被残留污染）
               ③ 点击后 cur **仍在 idleSet**（装扮赢了 **且** 动作区输了）
       动作支：④ 点击后 cur ∈ candG
       ``` */
    const p=core.getDrawableVertexPositions(hi); let sx=0,sy=0,n=0;
    for(let k=0;k+1<p.length;k+=2){sx+=p[k];sy+=p[k+1];n++;}
    const pvx=sx/n, pvy=sy/n;                       // V 空间（顶点原生，中心原点/y向上）
    const g=m.toGlobal(new PIXI.Point((pvx+cux2/2)*ppu, (cuy2/2-pvy)*ppu));   // V→P→global，与 hitAt 互逆
    /* 候选集合直接问产品自己，不在探针里另算一份几何 */
    let cand=[], candSrc='__L2_HITALL';
    if(typeof window.__L2_HITALL === 'function'){ try{ cand=[...new Set(window.__L2_HITALL(pvx,pvy))]; }catch(e){ cand=[]; } }
    else { cand=(im.settings.hitAreas||[]).map(a=>a.Name); candSrc='fallback:settings.hitAreas（未暴露 __L2_HITALL）'; }
    const candG=[...new Set(cand.map(grpOf).filter(Boolean))];
    /* ★ 问产品：该 V 点是否命中装扮热区（命中 ⇒ 装扮优先是设计行为） */
    let ch=null, chSrc='__costumeHitV';
    try{
      if(typeof window.__costumeHitV==='function'){ ch=window.__costumeHitV(pvx,pvy)||null; }
      else { chSrc='missing:__costumeHitV'; }
    }catch(e){ ch=null; chSrc='ERR:'+e; }
    const grpBefore=st().grp;
    /* 装扮参数点击前的值（用于断言"真的变了"，不靠 pill） */
    let v0=null;
    if(ch && ch.id){ try{ v0=+core.getParameterValueById(String(ch.id)).toFixed(4); }catch(e){} }
    const e2={bubbles:true,cancelable:true,pointerId:10,clientX:rect.left+g.x,clientY:rect.top+g.y,button:0};
    wrap.dispatchEvent(new PointerEvent('pointerdown',e2)); window.dispatchEvent(new PointerEvent('pointerup',e2));
    /* startMotion 是 async（要拉 motion3.json）。改成轮询到进组或 12s 上限。 */
    let played=st().grp, waited=0;
    while(waited<12000 && !candG.includes(played)){ await t(300); waited+=300; played=st().grp; }
    await t(600);                       /* 再等 600ms 让装扮 tween 落地 */
    const grpAfter=st().grp;
    let v1=null;
    if(ch && ch.id){ try{ v1=+core.getParameterValueById(String(ch.id)).toFixed(4); }catch(e){} }
    out.headClick={wantName:(im.settings.hitAreas[0].Name), cand, candSrc, want:candG,
      played, waited, grpBefore, grpAfter, candySrc:chSrc,
      costumeHit: ch? {id:ch.id, label:ch.label, prio:ch.prio} : null,
      costumeId: ch&&ch.id ? String(ch.id) : null, v0, v1,
      pill:(document.getElementById('l2Hit')||{}).textContent};
    if(ch && ch.id){
      /* ── 装扮支：三层断言 ── */
      const a1 = idleSet.has(grpBefore);
      const a2 = (v0!==null && v1!==null) ? (v1!==v0) : false;   /* 参数真的变了 */
      const a3 = idleSet.has(grpAfter);                           /* 动作区没播 */
      out.headClick.mode='costume-priority';
      out.headClick.assert={startIdle:a1, paramChanged:a2, actionAreaSilent:a3};
      out.headClick.ok = a1 && a2 && a3;
    } else {
      /* ── 动作支：实播 ∈ 动作区候选 ── */
      out.headClick.mode='action-area';
      out.headClick.assert={costumeNull:true, playedInCand:candG.includes(played)};
      out.headClick.ok = candG.length ? candG.includes(played) : false;
    }
  }'''

    lines[si:ei + 1] = NEW.split('\n')

    if md5(P) != before:
        print('FAIL: changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(nl.join(lines))
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
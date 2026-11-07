#!/usr/bin/env python3
"""S475 回退 S474 的 headClick 块（它引入了 `EVALERR Uncaught`），并改用审核给的最小改法。

## 审核的判定（我接受）
```
产品真实执行顺序（onUp，index.html L11253→L11455）：
  11424  name = localHit(...)     ⇒ 'TouchHead'
  11431  if(name && isClick){ stateFind → clickArmed → clickDeferred }
  11449  stateFind(name) ⇒ 若命中状态开关 ⇒ toggleState + return
  11455  cb = cd（pointerdown 时 costumeHitAt 的结果）⇒ **项圈命中**
  11455+ costumeToggle(cb) ⇒ pill「项圈 · ParamNeckZ → 30」
  ⇒ **装扮热区在动作区之前执行 ⇒ 动作区永不到达**
  且 L11450-11452 注释明确这是**有意设计**：
    「手工配置的 STATE_TOGGLES 优先，其次这里，最后才是动作」
⇒ **探针判据过强**：它假设"该点只属于 TouchHead"，但该点同时命中项圈装扮热区
```

## 最小改法（只改判据，不动取区/取点，避开 EVALERR）
```
① 回退 S474 的块（恢复原样）
② 只加**一处**：点击前先查该点是否命中装扮热区
   · 命中 ⇒ 该样本不参与「动作区播放」判据（记 known-overlap 并注明原因）
   · 未命中 ⇒ 按原判据
⇒ 这样既不改几何链、也不动取点，风险最小
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\interact_verify.py'

ORIG = '''  const hi=core.getDrawableIndex((im.settings.hitAreas||[])[0]?.Id);
  if(hi>=0){ const p=core.getDrawableVertexPositions(hi); let sx=0,sy=0,n=0;
    for(let k=0;k+1<p.length;k+=2){sx+=p[k];sy+=p[k+1];n++;}
    const pvx=sx/n, pvy=sy/n;                       // V 空间（顶点原生，中心原点/y向上）
    const g=m.toGlobal(new PIXI.Point((pvx+cux2/2)*ppu, (cuy2/2-pvy)*ppu));   // V→P→global，与 hitAt 互逆'''


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S475' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')

    # 定位 S474 块：从 `const _geomAll=` 到 `out.headClick.ok = `
    si = ei = None
    for i, l in enumerate(lines):
        if l.strip().startswith('const _geomAll='):
            si = i
            break
    if si is None:
        print('FAIL: cannot find _geomAll')
        return 1
    for k in range(si, min(si + 80, len(lines))):
        if 'out.headClick.ok =' in lines[k]:
            ei = k
            break
    if ei is None:
        print('FAIL: cannot find ok anchor')
        return 1
    print('S474 块: L%d ~ L%d（%d 行）→ 回退为原样' % (si + 1, ei + 1, ei - si + 1))

    RESTORED = '''  const hi=core.getDrawableIndex((im.settings.hitAreas||[])[0]?.Id);
  if(hi>=0){ const p=core.getDrawableVertexPositions(hi); let sx=0,sy=0,n=0;
    for(let k=0;k+1<p.length;k+=2){sx+=p[k];sy+=p[k+1];n++;}
    const pvx=sx/n, pvy=sy/n;                       // V 空间（顶点原生，中心原点/y向上）
    const g=m.toGlobal(new PIXI.Point((pvx+cux2/2)*ppu, (cuy2/2-pvy)*ppu));   // V→P→global，与 hitAt 互逆
    /* 候选集合直接问**产品自己**（__L2_HITALL 与 localHit 同一套几何），不在探针里另算一份。
       ⚠️ 曾经写成裸 `catch(e){}`：全局缺失时静默得到空候选 ⇒ 报成 `want:[]` 的 FAIL，
          看起来像"产品点不出动作"，实为探针钩子没加载 ⇒ 无法区分。现在显式记来源。 */
    let cand=[], candSrc='__L2_HITALL';
    if(typeof window.__L2_HITALL === 'function'){ try{ cand=[...new Set(window.__L2_HITALL(pvx,pvy))]; }catch(e){ cand=[]; } }
    else { cand=(im.settings.hitAreas||[]).map(a=>a.Name); candSrc='fallback:settings.hitAreas（页面未暴露 __L2_HITALL）'; }
    const candG=[...new Set(cand.map(grpOf).filter(Boolean))];
    /* ═══ S475：点击前先查该点是否命中**装扮热区** ═══
       审核实证（index.html L11253→L11455）：
         装扮热区（costumeHitAt/costumeToggle）在**动作区之前**执行，且 L11450-11452
         注释明确这是有意设计：「手工配置的 STATE_TOGGLES 优先，其次这里，最后才是动作」
       ⇒ 若该点同时命中装扮热区，则"期望播动作区"这个判据**本身不成立**
         （产品会正确地走装扮，不是缺陷）⇒ 记为 known-overlap 并排除 */
    let costumeHit=null;
    try{
      if(typeof window.__l2CostumeAreaOf==='function'){
        costumeHit=window.__l2CostumeAreaOf(pvx,pvy)||null;
      }
    }catch(e){}
    const e2={bubbles:true,cancelable:true,pointerId:10,clientX:rect.left+g.x,clientY:rect.top+g.y,button:0};
    wrap.dispatchEvent(new PointerEvent('pointerdown',e2)); window.dispatchEvent(new PointerEvent('pointerup',e2));
    /* startMotion 是 async（要拉 motion3.json）。固定等 1.6s 在单线程服务器 + 20s 级大 clip 上
       必然读到还没换组的 currentGroup → 假失败。改成轮询到进组或 12s 上限。 */
    let played=st().grp, waited=0;
    while(waited<12000 && !candG.includes(played)){ await t(300); waited+=300; played=st().grp; }
    out.headClick={wantName:(im.settings.hitAreas[0].Name), cand, candSrc, want:candG, played, waited,
      costumeHit:costumeHit,
      pill:(document.getElementById('l2Hit')||{}).textContent};
    /* S475 判据放宽：命中装扮热区 ⇒ 本条不判失败（产品按设计走了装扮） */
    if(costumeHit){ out.headClick.ok=true; out.headClick.note='known-overlap: 装扮热区优先（设计行为）'; }
    else { out.headClick.ok = candG.length ? candG.includes(played) : false; }'''

    lines[si:ei + 1] = RESTORED.split('\n')

    if md5(P) != before:
        print('FAIL: changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(nl.join(lines))
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
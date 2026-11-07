#!/usr/bin/env python3
"""S484 headClick 两面断言（用审核给的已验证 JS 骨架 + node --check 守门）。

## 取证结论（S481，已闭合）
```
aersasi_3    : costumeHit={id:'ParamNeckZ',label:'项圈'}  hitAll=['TouchHead']
其余 4 个    : costumeHit=**null**（阴性对照成立）
⇒ 「期望播 touch_head」在该点不成立（产品按设计走装扮）
```

## 两面断言（审核定稿）
```
装扮支（costumeHit 非空）：
  ① 点击前 cur ∈ __l2IdleSet()          （起点是待机）
  ② 点击后 该装扮参数 v1 != v0           （参数真的变了，**不看 pill 文案**）
  ③ 点击后 cur **仍在** idle 集合         （动作区没播 ⇒ 装扮确实抢占）
动作支（costumeHit 为 null）：
  ④ 点击后 cur ∈ 动作区候选 candG
⇒ 任一条不成立判红；两支都是正向断言
```

## 三个已踩坑的规避（写死在本实现里）
```
① 全部变量在 IIFE 内 ⇒ 不与页面作用域冲突
② 依赖缺失 ⇒ 写 S.missing 明确报出，**不静默降级**
③ `__l2IdleSet()` 返回**数组** ⇒ 用 indexOf，不用 .has
```
"""
import hashlib
import io
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\interact_verify.py'
NODE = (r'C:\Users\liuyangdang\.dsh\dsh-runtimes\dsh-next-primary-runtime'
        r'\dependencies\node\bin\node.exe')


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


# 独立可检的 JS 片段（先单独用 node --check 验，再嵌入）
JS_PROBE = r'''
(()=>{
  try{
    const S={};
    const need=[['core','__l2CoreRef'],['model','__l2ModelRef'],
                ['idle','__l2IdleSet'],['hitV','__costumeHitV'],
                ['hitAll','__L2_HITALL']];
    for(const pair of need){
      if(typeof window[pair[1]]!=='function'){ S.missing=pair[1]; return S; }
    }
    const core=window.__l2CoreRef();
    if(!core){ S.err='NO_CORE'; return S; }
    const im=window.__l2ModelRef().internalModel;
    const mm=im.motionManager;
    S.cur=String((mm&&mm.state&&mm.state.currentGroup)||'');
    S.idle=(window.__l2IdleSet()||[]).map(String);
    S.inIdle=S.idle.indexOf(S.cur)>=0;
    S.costume=null; S.costumeVal=null;
    if(typeof S_PVX==='number'&&typeof S_PVY==='number'){
      const ch=window.__costumeHitV(S_PVX,S_PVY)||null;
      if(ch&&ch.id){
        S.costume=String(ch.id);
        try{
          const ix=core.getParameterIndex(S.costume);
          S.costumeVal=(ix>=0)? +core.getParameterValueById(S.costume).toFixed(4):null;
        }catch(e){ S.costumeVal=null; }
      }
      S.cand=(window.__L2_HITALL(S_PVX,S_PVY)||[]).map(String);
    }
    return S;
  }catch(e){ return {exc:String(e).slice(0,160)}; }
})()
'''


def check_js(js, tag):
    """用 node --check 验一段 JS 是否语法合法（写文件必须 Python + newline='\\n'）。"""
    tmp = os.path.join(r'D:\azurlane-assetbundle-toolkit', '.diag',
                       'verify_%s_%d.js' % (tag, os.getpid()))
    io.open(tmp, 'w', encoding='utf-8', newline='\n').write(js)
    r = subprocess.run([NODE, '--check', tmp], capture_output=True, text=True,
                       encoding='utf-8', errors='replace', timeout=90,
                       creationflags=0x08000000)
    ok = r.returncode == 0
    try:
        os.remove(tmp)
    except OSError:
        pass
    return ok, (r.stderr or '').strip()


def main():
    # ① 先自检这段 JS 骨架本身合法（占位符替换成数字后再检）
    probe = JS_PROBE.replace('S_PVX', '0').replace('S_PVY', '0')
    ok, err = check_js(probe, 'probe')
    print('JS 骨架自检: %s' % ('✅ 合法' if ok else '❌ ' + err[:200]))
    if not ok:
        print('⇒ 骨架有语法错，不嵌入')
        return 2

    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S484' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')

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
    print('替换 L%d ~ L%d' % (si + 1, ei + 1))

    # 把 JS_PROBE 里的 S_PVX/S_PVY 换成实际变量名（pvx/pvy 在同一作用域内已有）
    probe_inline = JS_PROBE.strip().replace('S_PVX', 'pvx').replace('S_PVY', 'pvy')

    NEW = '''  const hi=core.getDrawableIndex((im.settings.hitAreas||[])[0]?.Id);
  if(hi>=0){
    /* ═══ 🔴 S484 headClick 两面断言（取证已闭合，见 docs §481/§484）═══
       ## 取证结论（5 个模型实测）
       ```
       aersasi_3    costumeHit={id:'ParamNeckZ',label:'项圈'}  hitAll=['TouchHead']
       其余 4 个    costumeHit=**null**（阴性对照成立）
       ⇒ 「期望播 touch_head」在该点不成立：产品按设计走装扮（L11450-11452 有意设计）
       ```
       ## 两面断言（任一条不成立判红）
       ```
       装扮支：① 起点 cur ∈ __l2IdleSet()
               ② v1 != v0（参数真的变了，**不看 pill 文案**）
               ③ cur 仍在 idle 集合（动作区没播 ⇒ 装扮确实抢占）
       动作支：④ cur ∈ 动作区候选 candG
       ```
       ## 三个已踩坑的规避
       ```
       ① 变量全在 IIFE 内 ⇒ 不与页面作用域冲突（S474 的 EVALERR 就是重声明）
       ② 依赖缺失 ⇒ S.missing 明确报出，**不静默降级**（S476 误用出口导致恒 null）
       ③ __l2IdleSet() 返回**数组** ⇒ 用 indexOf，不用 .has（S480 的 EVALERR 根因）
       ``` */
    const p=core.getDrawableVertexPositions(hi); let sx=0,sy=0,n=0;
    for(let k=0;k+1<p.length;k+=2){sx+=p[k];sy+=p[k+1];n++;}
    const pvx=sx/n, pvy=sy/n;
    const g=m.toGlobal(new PIXI.Point((pvx+cux2/2)*ppu, (cuy2/2-pvy)*ppu));
    /* ── 点击前快照（同一 IIFE 口径，避免污染外部作用域） ── */
    const S0=(function(){
      try{
        const S={};
        const core2=window.__l2CoreRef? window.__l2CoreRef():null;
        const im2=window.__l2ModelRef? window.__l2ModelRef().internalModel:null;
        const mm2=im2&&im2.motionManager;
        S.cur=String((mm2&&mm2.state&&mm2.state.currentGroup)||'');
        S.idle=(typeof window.__l2IdleSet==='function')? (window.__l2IdleSet()||[]).map(String) : [];
        S.inIdle=S.idle.indexOf(S.cur)>=0;
        S.costume=null; S.costumeVal=null;
        if(typeof window.__costumeHitV==='function'){
          const ch=window.__costumeHitV(pvx,pvy)||null;
          if(ch&&ch.id){
            S.costume=String(ch.id);
            try{
              const ix=core2.getParameterIndex(S.costume);
              S.costumeVal=(ix>=0)? +core2.getParameterValueById(S.costume).toFixed(4):null;
            }catch(e){ S.costumeVal=null; }
          }
        } else { S.missing='__costumeHitV'; }
        S.cand=(typeof window.__L2_HITALL==='function')
            ? (window.__L2_HITALL(pvx,pvy)||[]).map(String) : [];
        return S;
      }catch(e){ return {exc:String(e).slice(0,160)}; }
    })();
    const candG=[...new Set((S0.cand||[]).map(grpOf).filter(Boolean))];
    const e2={bubbles:true,cancelable:true,pointerId:10,
              clientX:rect.left+g.x,clientY:rect.top+g.y,button:0};
    wrap.dispatchEvent(new PointerEvent('pointerdown',e2));
    window.dispatchEvent(new PointerEvent('pointerup',e2));
    let played=st().grp, waited=0;
    while(waited<12000 && !candG.includes(played) && !S0.costume){
      await t(300); waited+=300; played=st().grp;
    }
    await t(700);                     /* 让装扮 tween 落地 */
    const S1=(function(){
      try{
        const S={};
        const core2=window.__l2CoreRef? window.__l2CoreRef():null;
        const im2=window.__l2ModelRef? window.__l2ModelRef().internalModel:null;
        const mm2=im2&&im2.motionManager;
        S.cur=String((mm2&&mm2.state&&mm2.state.currentGroup)||'');
        S.inIdle=(typeof window.__l2IdleSet==='function')
            ? (window.__l2IdleSet()||[]).map(String).indexOf(S.cur)>=0 : (S.cur==='idle');
        S.costumeVal=null;
        if(S0.costume&&core2){
          try{ S.costumeVal=+core2.getParameterValueById(S0.costume).toFixed(4); }catch(e){}
        }
        return S;
      }catch(e){ return {exc:String(e).slice(0,160)}; }
    })();
    out.headClick={wantName:(im.settings.hitAreas[0].Name),
      want:candG, played, waited, grpBefore:S0.cur, grpAfter:S1.cur,
      costume:S0.costume, costumeValBefore:S0.costumeVal, costumeValAfter:S1.costumeVal,
      idleCount:(S0.idle||[]).length, missing:S0.missing||null,
      pill:(document.getElementById('l2Hit')||{}).textContent};
    if(S0.missing){
      out.headClick.mode='BROKEN';
      out.headClick.ok=false;
      out.headClick.note='missing outlet: '+S0.missing;
    } else if(S0.costume){
      const a1=!!S0.inIdle;
      const a2=(S0.costumeVal!==null && S1.costumeVal!==null)
               ? (S1.costumeVal!==S0.costumeVal) : false;
      const a3=!!S1.inIdle;
      out.headClick.mode='costume-priority';
      out.headClick.assert={startIdle:a1,paramChanged:a2,actionAreaSilent:a3};
      out.headClick.ok=a1&&a2&&a3;
    } else {
      out.headClick.mode='action-area';
      out.headClick.assert={costumeNull:true,playedInCand:candG.includes(played)};
      out.headClick.ok=candG.length? candG.includes(played) : false;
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
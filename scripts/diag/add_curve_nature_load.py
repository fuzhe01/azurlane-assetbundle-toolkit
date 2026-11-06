#!/usr/bin/env python3
"""§346b 加曲线性质表加载（按行号插入，避免缩进失配）。"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'

BLOCK = [
    "    /* ---------- 曲线性质表（curve_nature.json，由 scripts/build_curve_nature.py 产出）----------",
    "       结构 {models: {模型key: {动作组: {参数名: \"const\" | \"anim\"}}}}。",
    "       ## 为什么需要它（§346 审核裁决）",
    "       ```",
    "       §312 的让路门是「曲线驱动 ⇒ 一律让路」，但曲线有两种性质：",
    "         const（定值，如 idle 里 ButtHeart1 = [0,0,0,8,0]）⇒ 压迫型 ⇒ **pin 应赢**",
    "         anim （真动画，如 touch_idle11 的 0→4→8→12）  ⇒ **pin 应让路**",
    "       ⇒ 一刀切会导致：idle/idle2 里的 ShoseOff/Stock 定值曲线也让路 ⇒ **「一只鞋」复发**",
    "       ```",
    "       缺失时 `_curveNatureOf` 返回 null ⇒ 让路门保守**让路**（与 §312 同，不引入新风险）。 */",
    "    let _cnatP=null, CURVE_NATURE=null;",
    "    try{ Object.defineProperty(window,'__CURVE_NATURE',{get:()=>CURVE_NATURE,configurable:true}); }catch(e){}",
    "    function loadCurveNature(){ return _cnatP||(_cnatP=(async()=>{",
    "    try{ const r=await fetch('./curve_nature.json?v='+ASSET_VER,{cache:'no-store'}); if(!r.ok) return {};",
    "      const j=await r.json(); return (j&&typeof j==='object')?j:{}; }catch(e){ return {}; }",
    "    })().then(j=>{ CURVE_NATURE=j; return j; })); }",
    "    /* 查询：`_curveNatureOf(动作组, 参数名)` ⇒ 'const' | 'anim' | null */",
    "    const _curveNatureOf=(g, p)=>{",
    "      try{",
    "        const m=(CURVE_NATURE&&CURVE_NATURE.models&&CURVE_NATURE.models[sk.key])||null;",
    "        if(!m) return null;",
    "        const gg=m[String(g)];",
    "        if(!gg) return null;",
    "        return gg[String(p)]||null;",
    "      }catch(e){ return null; }",
    "    };",
    "    try{ window.__l2CurveNatureOf=_curveNatureOf; }catch(e){}",
]


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'CURVE_NATURE' in text:
        print('⊘ 已有')
        return 0
    lines = text.split('\n')

    # 在 `let _touchP=null, TOUCHAREAS=null;` 之前插
    t = None
    for i, l in enumerate(lines):
        if 'let _touchP=null, TOUCHAREAS=null;' in l:
            t = i
            break
    if t is None:
        print('✗ 找不到插入点')
        return 1
    tail = '\r' if lines[t].endswith('\r') else ''
    print(f'插入点 L{t+1}')
    lines[t:t] = [s + tail for s in BLOCK]

    # 在 loadMotionCurveSets() 调用点旁加 loadCurveNature()
    out = '\n'.join(lines)
    lines2 = out.split('\n')
    c = None
    for i, l in enumerate(lines2):
        if l.strip() == 'loadMotionCurveSets();':
            c = i
            break
    if c is not None:
        tail2 = '\r' if lines2[c].endswith('\r') else ''
        ind = len(lines2[c]) - len(lines2[c].lstrip())
        lines2[c + 1:c + 1] = [(' ' * ind + 'loadCurveNature();' + tail2)]
        print(f'已加 loadCurveNature() 调用 @L{c+2}')
        out = '\n'.join(lines2)

    if md5(P) != before:
        print('✗ 写前变了')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(out)
    print(f'✅ 已加  md5 {before} -> {md5(P)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
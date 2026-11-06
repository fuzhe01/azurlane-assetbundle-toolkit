#!/usr/bin/env python3
"""§359b 加 `__MOC3_PARAMS` 的 window 出口（Set 形式，供 `_truthStateFor` 做 `has` 查询）。

## 为什么需要
```
§359 的新判据：`e.action ∈ 本模型 moc3 参数表` 才允许回退
⇒ 需要一个页面可读的参数表
⇒ 数据源：`Output/gallery_v2/moc3_params.json`（`scripts/build_moc3_params.py` 产出，
  用官方 py-moc3 读 section 48；自测 3/3：ougen_8=582 参数、lafeiii_3=464 参数）

## 形式
```
`window.__MOC3_PARAMS = { 模型key: Set<参数名> }`
⇒ 用 Set 而不是 Array：`has()` 是 O(1)，而 `_truthStateFor` 会在每帧的 pins 重建里被调用
⇒ 懒加载（第一次访问时 load），不阻塞模型加载主流程
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'

BLOCK = [
    "    /* ---------- moc3 参数表（moc3_params.json，由 scripts/build_moc3_params.py 产出）----------",
    "       结构 {模型key: [参数名...]}。**用途**：判断「某参数是否属于该模型」。",
    "       ## 为什么需要它（§359）",
    "       ```",
    "       `_truthStateFor` 的第四版判据要用「e.action ∈ 本模型 moc3」做回退条件",
    "       实测全库：param 空 + action ∈ moc3 的 **8 行**是可救的（§295 把它们整行丢了）",
    "       ```",
    "       ## 形式：Set（O(1) has）",
    "       ```",
    "       `_truthStateFor` 在 pins 重建路径上被调用，用 Array.includes 会 O(n)",
    "       ⇒ 转成 Set 缓存；懒加载（首次访问才 fetch），不阻塞模型加载",
    "       ``` */",
    "    let _moc3P=null, MOC3_PARAMS=null;",
    "    try{ Object.defineProperty(window,'MOC3_PARAMS',{get:()=>MOC3_PARAMS,configurable:true}); }catch(e){}",
    "    function loadMoc3Params(){ return _moc3P||(_moc3P=(async()=>{",
    "      try{ const r=await fetch('./moc3_params.json?v='+ASSET_VER,{cache:'no-store'}); if(!r.ok) return {};",
    "        const j=await r.json();",
    "        const out=Object.create(null);",
    "        for(const k in j){ if(Array.isArray(j[k])) out[k]=new Set(j[k]); }",
    "        return out; }catch(e){ return {}; }",
    "    })().then(j=>{ MOC3_PARAMS=j; return j; })); }",
    "    /* 只读出口：`_truthStateFor` 用 `window.__MOC3_PARAMS[sk.key].has(p)`",
    "       ⚠️ 必须在表到齐前返回 null（调用方据此**退回只用 e.param**，宁可少不写错） */",
    "    try{",
    "      Object.defineProperty(window,'__MOC3_PARAMS',{",
    "        get(){",
    "          if(!MOC3_PARAMS){ try{ loadMoc3Params(); }catch(e){} return null; }",
    "          return MOC3_PARAMS;",
    "        }, configurable:true });",
    "    }catch(e){}",
]


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'function loadMoc3Params()' in text:
        print('⊘ 已有')
        return 0
    lines = text.split('\n')
    # 插在 loadCurveNature 之后（那里已有同类懒加载模式）
    t = None
    for i, l in enumerate(lines):
        if 'function loadCurveNature()' in l:
            # 找该函数结束（下一行 `})().then(...)` 之后）
            for k in range(i, min(i + 8, len(lines))):
                if '})().then(j=>{ CURVE_NATURE=j; return j; })); }' in lines[k]:
                    t = k
                    break
            break
    if t is None:
        print('✗ 找不到 loadCurveNature 结束')
        return 1
    ind = len(lines[t]) - len(lines[t].lstrip())
    tail = '\r' if lines[t].endswith('\r') else ''
    print(f'插入点 L{t+1}（缩进 {ind}）')
    new = [(' ' * ind + s.strip()) + tail if s.strip() else tail for s in BLOCK]
    lines[t + 1:t + 1] = new

    out = '\n'.join(lines)
    if md5(P) != before:
        print('✗ 写前变了')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(out)
    print(f'✅ 已加  md5 {before} → {md5(P)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
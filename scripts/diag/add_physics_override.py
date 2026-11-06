#!/usr/bin/env python3
"""§332 physics 白名单复写：在 `beforeModelUpdate`（physics 之后）对白名单参数补写一次。

## 依据（审核的机制级证据）
```
physics 开：commit后=6  beforeModelUpdate=**0**  update后=0
physics 关：commit后=6  beforeModelUpdate=**6**  update后=6
⇒ 我们写 6 → physics 在 `beforeModelUpdate` **之前**把它改回 0 → 渲染用 0
⇒ `gaoxiong_7/Touch_drag21` 的滑块在物理开启时**渲染值恒为 0**
```

**精确影响面（产物已生成，自测通过）：2 个模型的 2 个参数**
```
gaoxiong_7    Touch_drag21
qiershazhi_2  touch_drag1
```

## 为什么必须挂在 `beforeModelUpdate`（不是 afterMotionUpdate）
```
vendor 帧序：... physics.evaluate(dt) → pose.updateParameters(dt)
             → emit("beforeModelUpdate") → model.update() → loadParameters()
⇒ physics 在 beforeModelUpdate **之前**跑 ⇒ 只有在 beforeModelUpdate（或更晚）
  复写才能压过 physics
⚠️ 审核纠正：「旧落点 beforeModelUpdate 更安全」这条对 physics **不成立** ——
   physics 也在它之前 ⇒ 新旧落点都救不了 ⇒ **必须在这一处显式复写**
```

## 实现（KaTeX 式：只在白名单里那次，零影响其它模型）
```
启动时读 Output/gallery_v2/physics_overrides.json
若本模型在白名单里 ⇒ 在 beforeModelUpdate 挂一个「只写这几个参数」的复写器
写入值 = paramExec 的裁决值（用 __l2TruthFor 或 commit 的 last 值）
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'
N = '\r\n'

ANCHOR = "    mdl.internalModel.on('afterMotionUpdate', stateApply);"

INJECT = N.join([
    "    mdl.internalModel.on('afterMotionUpdate', stateApply);",
    "    /* ═══ 🔴 2026-11-06（§332）**physics 白名单复写** ═══",
    "       ## 问题（审核的机制级证据）",
    "       ```",
    "       physics 开：commit后=6  beforeModelUpdate=**0**  update后=0",
    "       physics 关：commit后=6  beforeModelUpdate=**6**  update后=6",
    "       ⇒ 我们写 6 → physics 在 beforeModelUpdate **之前**把它改回 0 → 渲染用 0",
    "       ⇒ `gaoxiong_7/Touch_drag21` 的滑块在物理开启时渲染值恒为 0",
    "       ```",
    "       ## 为什么挂在 beforeModelUpdate",
    "       ```",
    "       vendor 帧序：physics.evaluate → pose → **emit(beforeModelUpdate)** → model.update",
    "       ⇒ physics 在它之前跑 ⇒ 只有这里（或更晚）复写才能压过 physics",
    "       ⚠️ 审核纠正：`beforeModelUpdate` 也在 physics 之后 ⇒ 新旧落点都救不了",
    "          ⇒ **必须在这一处显式复写**，不是靠落点优先级",
    "       ```",
    "       ## 影响面（产物自测通过，精确 2 条）",
    "       ```",
    "       gaoxiong_7    Touch_drag21",
    "       qiershazhi_2  touch_drag1",
    "       ```",
    "       ## 实现要点",
    "       ```",
    "       · 白名单从 Output/gallery_v2/physics_overrides.json 读（异步，失败则空 ⇒ 零影响）",
    "       · 值来源：`paramExec` 的裁决意图 —— 用 `window.__l2TruthFor`/commit watch；",
    "         退而用 `core.getParameterValueById`（此时 core 里是 commit 写后的值，physics 尚未跑）",
    "         ⚠️ 但 beforeModelUpdate 时 core 已被 physics 改了 ⇒ **必须用 paramExec 的意图值**",
    "       · 只写白名单里的参数，其它模型完全不受影响",
    "       ``` */",
    "    let _physOverNames=null;   /* null=未加载 / [] = 本模型不在白名单 */",
    "    try{",
    "      const _poUrl=P+'gallery_v2/physics_overrides.json?v='+((window.ASSET_VER)||0);",
    "      fetch(_poUrl).then(r=>r.ok?r.json():null).then(j=>{",
    "        try{",
    "          const m=j&&j.models&&j.models[sk.key];",
    "          _physOverNames = Array.isArray(m) ? m.slice() : [];",
    "          window.__l2PhysOverNames=()=>_physOverNames;",
    "        }catch(e){ _physOverNames=[]; }",
    "      }).catch(()=>{ _physOverNames=[]; });",
    "    }catch(e){ _physOverNames=[]; }",
    "    /* 复写器：physics 之后、model.update 之前，把这几个参数写回 paramExec 的裁决值 */",
    "    try{",
    "      mdl.internalModel.on('beforeModelUpdate', ()=>{",
    "        try{",
    "          if(!_physOverNames||!_physOverNames.length) return;",
    "          const _last=(paramExec&&paramExec.getLast)?paramExec.getLast():null;",
    "          if(!_last) return;",
    "          for(const nm of _physOverNames){",
    "            const want=_last[nm];",
    "            if(want===undefined) continue;",
    "            try{ core.setParameterValueById(nm, want); }catch(e){}",
    "            try{ window.__l2PhysOverWrites=(window.__l2PhysOverWrites||0)+1; }catch(e){}",
    "          }",
    "        }catch(e){ try{ window.__l2PhysOverErr=String(e).slice(0,120); }catch(e2){} }",
    "      });",
    "    }catch(e){}",
])


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if '_physOverNames' in text:
        print('⊘ 已加')
        return 0
    if ANCHOR not in text:
        print('✗ 锚点不存在')
        return 1
    n = text.count(ANCHOR)
    if n != 1:
        print(f'✗ 锚点出现 {n} 次')
        return 1
    if md5(P) != before:
        print('✗ 写前变了')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(text.replace(ANCHOR, INJECT, 1))
    print(f'✅ 已加  md5 {before} → {md5(P)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
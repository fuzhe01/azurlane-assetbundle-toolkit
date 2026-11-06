#!/usr/bin/env python3
"""§334 修 §332 的 **NaN 静默污染**（审核实测最严重问题）+ 复写器监听泄漏。

## 缺陷（审核实测，确凿三次）
```
L9379-9381（我的代码）：
  const want=_last[nm];                    // want = {val:4, prio:40, blend:0} ← **对象**
  core.setParameterValueById(nm, want);    // 传对象，不是数字

vendor setParameterValueByIndex 逐字：
  if (maximumValues[ix] < value) value = maximum;    // 对象 < 数字 恒 false ⇒ 不夹紧
  if (minimumValues[ix] > value) value = minimum;    // 恒 false ⇒ 不夹紧
  _parameterValues[ix] = weight==1 ? value : ...;    // **Float32Array 赋对象 ⇒ NaN，不抛异常**
```

### 实测证据
```
① getLast() 真实结构：{val:4, prio:40, blend:0}
② overWrites=6, overErr=null          ← 我的验收看到的「假绿灯」
③ raw Float32Array 读数（不过 JSON.stringify，NaN 会变 null）：
   Touch_drag21 = **NaN × 6/6 帧**
   Touch_drag19 = NaN × 0/6 帧（对照，正常）
④ 手工传对象 → NaN；手工传数字 4 → 读回 4
```

**⇒ 后果：`gaoxiong_7/Touch_drag21`、`qiershazhi_2/touch_drag1` 驱动的 drawable 每帧拿 NaN ⇒ 整块不可见。**
**⇒ 我把「数值被吃」换成了「NaN 污染」—— 更严重。**

## 修法（审核给的三处 + 我加的命名）
```
① `const want=_last[nm]` → 取 `.val`（getLast 返回 {val,prio,blend} 对象）
② 加 `isFinite` 守卫（否则 NaN 还能进来）
③ 复写器**具名**（`const _physOver=()=>{...}`），`my.off` 补 `off('beforeModelUpdate', _physOver)`
   —— 现在是匿名内联箭头 ⇒ my.off 里引用不到 ⇒ **第三个监听泄漏**（审核实测 n=2 names=['anon','anon']）
```

## ⚠️ 我的验收为什么没拦住（审核直接指出，我接受）
```
我读的是 `commit` 之后的 `core.getParameterValueById`
⇒ 那时 loadParameters 已把值复回快照 ⇒ 读到的是快照值，不是**渲染真正用的值**
⇒ 这和审核在 ④-4 上踩的坑是**同一个**（读回点选错）

正确验收点（二选一）：
  · `core.update` 入口读（physics/pose 之后、loadParameters 之前）
  · raw `core._model.parameters.values[ix]`（Float32Array 原始数组）
⚠️ **不能过 JSON.stringify**（NaN 会序列化成 null，会被误读成「读不到」）
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'
N = '\r\n'

OLD = N.join([
    "      try{",
    "        mdl.internalModel.on('beforeModelUpdate', ()=>{",
    "          try{",
    "            if(!_physOverNames||!_physOverNames.length) return;",
    "            const _last=(paramExec&&paramExec.getLast)?paramExec.getLast():null;",
    "            if(!_last) return;",
    "            for(const nm of _physOverNames){",
    "              const want=_last[nm];",
    "              if(want===undefined) continue;",
    "              try{ core.setParameterValueById(nm, want); }catch(e){}",
    "              try{ window.__l2PhysOverWrites=(window.__l2PhysOverWrites||0)+1; }catch(e){}",
    "            }",
    "          }catch(e){ try{ window.__l2PhysOverErr=String(e).slice(0,120); }catch(e2){} }",
    "        });",
    "      }catch(e){}",
])

NEW = N.join([
    "      /* 🔴 2026-11-06（§334）**具名 + 取 .val + isFinite 守卫** —— 修 §332 的 NaN 静默污染",
    "         ## 缺陷（审核实测确凿）",
    "         ```",
    "         §332 原代码：`const want=_last[nm]; core.setParameterValueById(nm, want);`",
    "         `getLast()` 返回的是 **{val:4, prio:40, blend:0}** 对象，不是数字",
    "         vendor 的 setParameterValueByIndex 里 `maximumValues[ix] < 对象` 恒 false ⇒ 不夹紧",
    "         再把对象赋给 Float32Array ⇒ **NaN，且不抛异常**",
    "         实测：Touch_drag21 = NaN × 6/6 帧（raw Float32Array 读数）",
    "         对照 Touch_drag19 = NaN × 0/6 帧",
    "         ⇒ 我把「数值被吃」换成了「NaN 污染」，更严重",
    "         ```",
    "         ## 我的验收为什么没拦住（审核指出，我接受）",
    "         ```",
    "         我读的是 commit 之后的 `core.getParameterValueById`",
    "         ⇒ 那时 loadParameters 已把值复回快照 ⇒ 读到的是快照值，**不是渲染真正用的值**",
    "         ⇒ 与审核在 ④-4 上踩的坑是同一个（读回点选错）",
    "         正确验收点：`core.update` 入口，或 raw `core._model.parameters.values[ix]`",
    "         ⚠️ 不能过 JSON.stringify（NaN 会序列化成 null）",
    "         ```",
    "         ## 为什么同时要具名",
    "         ```",
    "         原为匿名内联箭头 ⇒ `my.off` 里引用不到 ⇒ 每换肤多一个监听泄漏",
    "         （审核实测 beforeModelUpdate 的 names=['anon','anon']，n=2）",
    "         ``` */",
    "      const _physOver=()=>{",
    "        try{",
    "          if(!_physOverNames||!_physOverNames.length) return;",
    "          const _last=(paramExec&&paramExec.getLast)?paramExec.getLast():null;",
    "          if(!_last) return;",
    "          for(const nm of _physOverNames){",
    "            const want=_last[nm];",
    "            if(want===undefined||want===null) continue;",
    "            /* ★ 审核的修法：getLast 返回 {val,prio,blend} ⇒ 必须取 .val */",
    "            const v=(typeof want==='object')?want.val:want;",
    "            if(v===undefined||v===null) continue;",
    "            if(!isFinite(v)) continue;        /* 防 NaN/Infinity 再进来 */",
    "            try{ core.setParameterValueById(nm, +v); }catch(e){}",
    "            try{ window.__l2PhysOverWrites=(window.__l2PhysOverWrites||0)+1; }catch(e){}",
    "          }",
    "        }catch(e){ try{ window.__l2PhysOverErr=String(e).slice(0,120); }catch(e2){} }",
    "      };",
    "      try{ mdl.internalModel.on('beforeModelUpdate', _physOver); }catch(e){}",
    "      try{ window.__l2PhysOverRef=()=>_physOver; }catch(e){}",
])

OFF_OLD = "      try{ if(typeof _frz==='function') mdl.internalModel.off('beforeModelUpdate', _frz); }catch(e){}"
OFF_NEW = N.join([
    "      try{ if(typeof _frz==='function') mdl.internalModel.off('beforeModelUpdate', _frz); }catch(e){}",
    "      /* §334：复写器已具名 ⇒ 必须解绑（原为匿名内联箭头 ⇒ my.off 引用不到 ⇒ 每次换肤多一个泄漏） */",
    "      try{ if(typeof _physOver==='function') mdl.internalModel.off('beforeModelUpdate', _physOver); }catch(e){}",
])


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if '§334' in text:
        print('⊘ 已修')
        return 0
    for name, old, want in (('复写器', OLD, 1), ('my.off', OFF_OLD, 1)):
        n = text.count(old)
        if n != want:
            print(f'✗ {name}: 期望 {want} 次，实际 {n} 次')
            return 1
    text = text.replace(OLD, NEW, 1).replace(OFF_OLD, OFF_NEW, 1)
    if md5(P) != before:
        print('✗ 写前变了')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(text)
    print(f'✅ 已修  md5 {before} → {md5(P)}')
    print(f'   setParameterValueById(nm, want) 残留: {text.count("setParameterValueById(nm, want)")}')
    print(f'   _physOver 具名: {text.count("_physOver")} 处')
    return 0


if __name__ == '__main__':
    sys.exit(main())
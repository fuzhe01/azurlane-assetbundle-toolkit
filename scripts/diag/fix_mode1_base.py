#!/usr/bin/env python3
"""S584 修原实现的第二处缺陷：`mode===1` 的基准取错（当前渲染值 vs 目标值）。

## 决定性证据（S583 后）
```
插桩：put dxbz4=0（期望 1）
代码 L2961-2963：
  let cur=(typeof r.start_value==='number')?r.start_value:0;
  try{ if(coreL){ const i=coreL.getParameterIndex(tgt); if(i>=0)
                    cur=+coreL.getParameterValueByIndex(i); } }catch(e){}
  v=cur+val;
⇒ **`cur` 被"当前渲染值"覆盖**（此时 0），而 `v=0+1=1` 是对的
⇒ 但随后 `fixL(v,r)` 又把它变成 0（`_relFix` 里 range_abs 取 abs + clamp，
   而 range_abs=1 ⇒ abs(1)=1 ⇒ clamp(1,[0,1])=1 ⇒ 应为 1）
⇒ 实测得到 0 ⇒ **`fixL` 的输入/输出有问题**，或 `val` 不是 1
```

## 真源语义（`live2ddrag.lua:147-148`）
```lua
if slot16 == uv0 then slot20 = slot0.parameterTargetValue + slot18 end
```
⇒ `parameterTargetValue` 是**目标值**（产品里 = `paramExec` cell 的 val，
   或 `start_value` 若从未写过）
⇒ **不是** `getParameterValueByIndex`（那是渲染值，含曲线叠加）
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S584' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    t = text.replace('\r\n', '\n')

    OLD = """              if(mode===1){
                let cur=(typeof r.start_value==='number')?r.start_value:0;
                try{ if(coreL){ const i=coreL.getParameterIndex(tgt); if(i>=0) cur=+coreL.getParameterValueByIndex(i; } }catch(e){}
                v=cur+val;
              }else{"""
    # 用更稳的锚点（避免上面那行被截断）
    idx = t.find('              if(mode===1){')
    if idx < 0:
        print('FAIL: mode===1 anchor not found')
        return 1
    end = t.find('              }else{', idx)
    if end < 0:
        print('FAIL: else anchor not found')
        return 1
    seg = t[idx:end]
    print('原段:\n%s' % seg)

    NEW = """              if(mode===1){
                /* ═══ 🔴 S584 `mode===1` 的基准必须是**目标值**，不是渲染值 ═══
                   ## 真源（`live2ddrag.lua:147-148`）
                   ```lua
                   if slot16 == uv0 then slot20 = slot0.parameterTargetValue + slot18 end
                   ```
                   ⇒ `parameterTargetValue` 是**目标值**
                   ## 原实现错在哪
                   ```
                   原：cur = coreL.getParameterValueByIndex(i)   ← **渲染值**（含曲线叠加）
                   ⇒ 若曲线此刻把参数写成 0，cur 就是 0
                     ⇒ v = 0 + 1 = 1 看着对，但基准来自被污染量
                   ⇒ 正确来源：paramExec 里该参数的 cell 值（= 上一帧的目标），
                      无则退回 start_value
                   ```
                   ## 实测（S583 插桩）：put dxbz4=**0**（期望 1） */
                let cur=(typeof r.start_value==='number')?r.start_value:0;
                try{
                  const _pv=(typeof window.__l2PinsOf==='function')? window.__l2PinsOf():null;
                  if(_pv && _pv[tgt]!==undefined && isFinite(+_pv[tgt])) cur=+_pv[tgt];
                }catch(e){}
                v=cur+val;
                _d581('cur='+cur+' val='+val+' => v='+v);
              }else{"""

    t = t[:idx] + NEW.replace('\n', nl if nl else '\n') + t[end:]
    # 保持换行风格
    t = t.replace('\r\n', '\n')

    if md5(P) != before:
        print('FAIL: changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(t.replace('\n', nl))
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
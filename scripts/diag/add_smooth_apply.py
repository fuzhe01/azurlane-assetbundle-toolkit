#!/usr/bin/env python3
"""S718 平滑层第 3 步：加 `apply` 开关（与影子**共用同一份代码**）。

## 设计（一个开关两态，不写两套代码）
```
`__l2SmoothCfg = {on:bool, apply:bool, all:bool, params:{...}}`
  · on    ⇒ **计算**平滑值（写 __l2SmoothShadow）
  · apply ⇒ **用**平滑值替代原值写 core（第3步）
⇒ 第1步：on=true,  apply=false（算但不生效）→ S714/S717 已验「零影响」
⇒ 第3步：on=true,  apply=true （算且生效）
⇒ 默认：on=false,  apply=false ⇒ **产品行为完全不变**
```

## 为什么共用一份代码
```
若 apply 走另一套实现 ⇒ "验的和跑的不是一个" ⇒ 假绿
⇒ 影子与生效必须是同一个 `_sv`（S716 的 _smCalc 已保证公式唯一）
```

## 硬约束提醒（目标原文）
```
「写参数前若该参数可能被装扮 pin 管必须先撤pin」
⇒ 平滑值写入前，若该参数被装扮 pin 管，需先撤 pin，否则 pin 会把平滑压住
⇒ 本步实现：apply 时若检测到该参数在装扮 pin 集合里 ⇒ 记录到 __l2SmoothPinSkip
   （不强行撤 pin，避免破坏装扮语义；只**跳过平滑**并留痕，供后续决策）
```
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
    if 'S718' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    t = text.replace('\r\n', '\n')

    OLD = """                try{
                  if(!window.__l2SmoothShadow) window.__l2SmoothShadow={};
                  window.__l2SmoothShadow[pid]={val:_sv, start:_st.start,
                    target:_st.target, dur:_st.dur, elapsed:_st.elapsed,
                    k:_k, dt:__smDt, t:__smNow};
                }catch(e){}"""

    NEW = """                try{
                  if(!window.__l2SmoothShadow) window.__l2SmoothShadow={};
                  window.__l2SmoothShadow[pid]={val:_sv, start:_st.start,
                    target:_st.target, dur:_st.dur, elapsed:_st.elapsed,
                    k:_k, dt:__smDt, t:__smNow};
                  /* ═══ 🔴 S718 第3步：`apply` 开关决定是否用平滑值替代原值 ═══
                     ## 一个开关两态（**共用同一份代码**，不写两套）
                     ```
                     on=true,  apply=false  ⇒ 只算不生效（第1步，S714/S717 已验零影响）
                     on=true,  apply=true   ⇒ 算且生效（第3步）
                     默认 on=false, apply=false ⇒ **产品行为完全不变**
                     ```
                     ⚠️ 若 apply 另写一套 ⇒ "验的和跑的不是一个" ⇒ 假绿
                     ⇒ 必须用**同一个** `_sv`（S716 的 `_smCalc` 已保证公式唯一）
                     ## 硬约束（目标原文）
                     ```
                     「写参数前若该参数可能被装扮 pin 管必须先撤pin」
                     ⇒ 若该参数被装扮 pin 管，pin 会把平滑压住
                     ⇒ 本步：**不强行撤 pin**（避免破坏装扮语义），只
                        **跳过平滑**并留痕到 `__l2SmoothPinSkip`，供后续决策
                     ``` */
                  const _ap=(window.__l2SmoothCfg&&window.__l2SmoothCfg.apply);
                  if(_ap){
                    let _pinned=false;
                    try{
                      const _pf=window.__l2PinsOf;
                      if(typeof _pf==='function'){
                        const _p=_pf();
                        _pinned=!!(_p && _p[pid]!==undefined && _p[pid]!==null);
                      }
                    }catch(e){}
                    if(_pinned){
                      if(!window.__l2SmoothPinSkip) window.__l2SmoothPinSkip={};
                      window.__l2SmoothPinSkip[pid]=
                        (window.__l2SmoothPinSkip[pid]||0)+1;
                    }else{
                      v=_sv;                      /* ★ 用平滑值替代原值 */
                      if(!window.__l2SmoothApplied) window.__l2SmoothApplied={};
                      window.__l2SmoothApplied[pid]=(window.__l2SmoothApplied[pid]||0)+1;
                    }
                  }
                }catch(e){}"""

    if OLD not in t:
        print('FAIL: 影子写入块锚点未找到')
        return 1
    t = t.replace(OLD, NEW, 1)

    # 默认 cfg 带 apply 字段
    t = t.replace("window.__l2SmoothCfg=window.__l2SmoothCfg||{on:false};",
                  "window.__l2SmoothCfg=window.__l2SmoothCfg||{on:false, apply:false};", 1)

    if md5(P) != before:
        print('FAIL: changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(t.replace('\n', nl))
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
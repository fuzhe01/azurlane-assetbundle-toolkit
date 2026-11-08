#!/usr/bin/env python3
"""S806 补 1.4：加 target 访问器（让"门读 target"有落地基础）。

## S805 实测结论（决定性）
```
① 平滑层三值齐全且工作正常：
   shadow: {val:0.933, start:1, target:0, dur:1200, elapsed:80, k:0.067, dt:20}
   ⇒ **1.2 的「三值语义」已由平滑层提供**

② 但**没有对外可读的 target 访问器**：
   __l2TargetOf / __l2SmoothTarget / __l2Target / __l2ParamTarget / __l2SmoothStateOf
   ⇒ 全部 **undefined**
   ⇒ 产品内部有 `_smSt[pid].target`，但**探针/其他代码读不到**
   ⇒ **这正是 1.4「门改读参数 target 不读 core」的真实缺口**：
      不是"没有 target 概念"，而是"target 语义存在但不可读、无判定点"
```

## 真源语义（1.4 要复刻的）
```
live2ddrag.lua:8565-8570（PROJECT_STATUS 已引）
  if _parameterUpdateFlag and parameterValue ~= parameterTargetValue then
      if math.abs(parameterValue - parameterTargetValue) < 0.05 then
          setParameterValue(parameterTargetValue)     -- ★ 用 target 判定"到达"
⇒ 即：**判定"是否到达"用 |value - target|，不用别的基准**
```

## 本步只做一件事（最小、可验证、不改变现有行为）
```
加三个**只读**出口（不改任何写入逻辑）：
  window.__l2TargetOf(pid)      → 当前平滑目标值（无则 null）
  window.__l2SmoothStateOf(pid) → {start,target,elapsed,dur,k,val}
  window.__l2ReachedOf(pid, tol) → 按真源语义判定"是否到达"（|val-target| < tol）
```
⚠️ 目标硬约束：「写参数前若该参数可能被装扮 pin 管必须先撤 pin」
   ⇒ 本步**只读不写** ⇒ 不触发该约束。但访问器里要**显式声明这一点**（防后来人误用成写入口）。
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
    t = io.open(P, encoding='utf-8', newline='').read()
    if 'S806' in t:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in t else '\n'
    s = t.replace('\r\n', '\n')

    # 找 __l2SmoothCalc 的导出块，在其后追加 target 访问器
    ANCHOR = "        window.__l2SmoothCalc=_smCalc;"
    if ANCHOR not in s:
        print('FAIL: __l2SmoothCalc 锚点未找到')
        return 1

    ADD = ANCHOR + """
        /* ═══ 🔴 S806 补 1.4：target 的**只读**访问器 ═══
           ## 为什么需要（S805 实测）
           ```
           平滑层内部有 `_smSt[pid].target`（三值齐全：start/target/elapsed）
           但**没有任何对外可读的出口**：
             __l2TargetOf / __l2SmoothTarget / __l2Target / __l2ParamTarget /
             __l2SmoothStateOf  →  **全部 undefined**
           ⇒ 产品内部有语义，外部（探针/判定逻辑）读不到
           ⇒ 这正是 1.4「门读 target 不读 core」的真实缺口
             （不是"没有 target 概念"，而是"target 存在但不可读、无判定点"）
           ```
           ## 真源语义（1.4 要复刻的，live2ddrag.lua:8565-8570）
           ```
           if _parameterUpdateFlag and parameterValue ~= parameterTargetValue then
               if math.abs(parameterValue - parameterTargetValue) < 0.05 then
                   setParameterValue(parameterTargetValue)   -- ★ 用 target 判定"到达"
           ⇒ 判定基准是 **|value - target|**，不是别的
           ```
           ## ⚠️ 硬约束（目标原文）
           ```
           「写参数前若该参数可能被装扮 pin 管必须先撤 pin」
           ⇒ 本组出口**只读不写**，不触发该约束
           ⇒ 后来人若要基于它们加**写入**逻辑，必须先撤 pin
           ```
           ## 判据
           ```
           三个出口必须可调用且返回类型正确；`__l2ReachedOf` 的语义与真源一致
           （|val - target| < tol ⇒ 到达）
           ``` */
        window.__l2SmoothStateOf=(pid)=>{
          /* 只读：返回该参数的平滑状态快照（无则 null） */
          try{
            const st=_smSt[pid];
            if(!st) return null;
            return {start:st.start, target:st.target, elapsed:st.elapsed,
                    dur:st.dur,
                    k:(st.dur>0? Math.min(1, st.elapsed/st.dur) : 1),
                    val:_smCalc(st.start, st.target, st.dur, st.elapsed)};
          }catch(e){ return null; }
        };
        window.__l2TargetOf=(pid)=>{
          /* 只读：目标值。无平滑状态时返回 null（**不是 0** —— 避免"未观测≠不存在"混同） */
          try{
            const st=_smSt[pid];
            return st? st.target : null;
          }catch(e){ return null; }
        };
        window.__l2ReachedOf=(pid, tol)=>{
          /* 只读：按真源语义判定"是否到达"= |val - target| < tol
             ⚠️ 返回三态（S799 判据）：
                {ok:true, reached:true|false, val, target}  ← 可判
                {ok:false, why:'NO_SMOOTH_STATE'}           ← 读不到
             ⚠️ 只读，不写任何参数；要写必须先撤 pin。 */
          try{
            const st=_smSt[pid];
            if(!st) return {ok:false, why:'NO_SMOOTH_STATE'};
            const val=_smCalc(st.start, st.target, st.dur, st.elapsed);
            const t=(typeof tol==='number')? tol : 0.05;
            return {ok:true, reached:(Math.abs(val - st.target) < t),
                    val:val, target:st.target, tol:t};
          }catch(e){
            return {ok:false, why:'EXCEPTION', msg:String(e&&e.message||e).slice(0,80)};
          }
        };"""

    s = s.replace(ANCHOR, ADD, 1)

    if md5(P) != before:
        io.open(P, 'w', encoding='utf-8', newline=nl).write(s.replace('\n', nl))
        print('OK md5 %s -> %s' % (before, md5(P)))
    else:
        print('无改动')
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
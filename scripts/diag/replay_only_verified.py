#!/usr/bin/env python3
"""S599 用 git 恢复 index.html 到 HEAD，只重放**经证实的正确修复**（S583 + S584）。

## 决策依据（本轮实测）
```
✅ 保留（经 WF-16 无关步骤实测验证）：
   S583：`execL` 用 `__l2ParamExecPut`（原 `execL(tgt,v,prio)` 把对象当函数 ⇒ TypeError）
   S584：`mode===1` 基准用目标值（原用渲染值 ⇒ put dxbz4=0 而非 1）
   ⇒ 这两处让"命中但写不进"变成"能写入"

❌ 丢弃（造成 WF-16 第 9/15 步回归）：
   S586/S588/S597：把通道 1 移出 `if(idleSet.has(g))`
   ⇒ 让 change 路径对**非待机组**也写值 ⇒ 立即置 12 ⇒ 抹掉曲线渐显
   ⇒ 第 9/15 步红（心形看不见）
   ⇒ 根因是架构级：paramExec 是「每帧覆盖渲染值」，
      而真源是「写目标值一次 + 渲染值平滑追踪」
      ⇒ 没有"目标/渲染"两层 ⇒ 启用 change 必然与曲线冲突

   S588 通道 3 去 `_idleChange` 门槛 ⇒ 每次播待机组都写 pins ⇒ 第 4 步红

❌ 丢弃：S581/S582/S582 的插桩诊断（_d581）—— 已完成使命，不再需要
```

## 结论
```
· 恢复 HEAD（v10 状态，WF-16 19 步全绿）
· 只重放 S583 + S584（两处**不影响曲线交互**的接口修复）
· 通道 1/3 的触发位置**保持 HEAD 原样**
· 剩余架构缺口（paramExec 目标/平滑两层）记为独立任务，不在本轮
```
"""
import io
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
P = ROOT + r'\gallery_src\index.html'


def main():
    # ① 恢复 HEAD
    r = subprocess.run(['git', 'checkout', 'HEAD', '--', 'gallery_src/index.html'],
                       cwd=ROOT, capture_output=True, text=True,
                       encoding='utf-8', errors='replace',
                       creationflags=0x08000000)
    print('git checkout rc=%d %s' % (r.returncode, (r.stderr or '')[:120]))
    if r.returncode != 0:
        return 1

    text = io.open(P, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in text else '\n'
    t = text.replace('\r\n', '\n')
    print('恢复后行数: %d' % len(t.split('\n')))

    # ② 重放 S583：execL 接口
    OLD = """        const execL=(window.__l2ParamExecRef && window.__l2ParamExecRef()) || null;"""
    NEW = """        /* ═══ 🔴 S583 修 `execL` 接口（经实测验证）═══
           ## 缺陷
           ```
           `window.__l2ParamExecRef()` 返回的是 **paramExec 对象**
           （定义处：`window.__l2ParamExecRef=()=>paramExec;`）
           而原代码把它当**函数**调用：`execL(tgt, v, prio)`
           ⇒ TypeError: execL is not a function
           ⇒ 被 `catch(e){}` **静默吞掉** ⇒ n 恒 0 ⇒ 该行"命中但没写入"
           ```
           ## 决定性证据（插桩读 __l2LADbgArr）
           ```
           "match param=dxbz4 hit=touchdrag3 val=1"        ← 匹配完全正确
           "put-fail:TypeError: execL is not a function"   ← 写入时炸
           "done n=0"
           ```
           ## 修法：改用已存在的正确出口
           `window.__l2ParamExecPut=(pid,v,prio)=>paramExec.put(pid,v,prio)` */
        const execL=(typeof window.__l2ParamExecPut==='function')
                    ? window.__l2ParamExecPut : null;"""
    if OLD not in t:
        print('FAIL: execL 锚点未找到')
        return 1
    t = t.replace(OLD, NEW, 1)

    # ③ 重放 S583 的 put 调用（去掉 _d581 插桩，只保留错误可见）
    OLD2 = """              try{ if(execL){ execL(tgt, v, (window.__l2PSTATE||30)); n++; } }catch(e){}"""
    NEW2 = """              if(!execL){
                try{ window.__l2ListenerErr='NO_EXEC(pid='+String(tgt)+')'; }catch(e0){}
                continue;
              }
              try{
                execL(tgt, v, (window.__l2PSTATE||30));
                n++;
              }catch(e){
                /* S583 不再静默：把错误写出来 */
                try{ window.__l2ListenerErr='PUT_FAIL:'+String(e).slice(0,120); }catch(e2){}
              }"""
    if OLD2 not in t:
        print('FAIL: put 锚点未找到')
        return 1
    t = t.replace(OLD2, NEW2, 1)

    # ④ 重放 S584：mode===1 基准取目标值
    idx = t.find('              if(mode===1){')
    if idx < 0:
        print('FAIL: mode===1 锚点未找到')
        return 1
    end = t.find('              }else{', idx)
    if end < 0:
        print('FAIL: else 锚点未找到')
        return 1
    NEW3 = """              if(mode===1){
                /* ═══ 🔴 S584 `mode===1` 的基准必须是**目标值**，不是渲染值 ═══
                   ## 真源（live2ddrag.lua:147-148）
                   ```lua
                   if slot16 == uv0 then slot20 = slot0.parameterTargetValue + slot18 end
                   ```
                   ⇒ 基准是 **parameterTargetValue**（目标值）
                   ## 原实现错在哪
                   ```
                   cur = coreL.getParameterValueByIndex(tgt)   ← **渲染值**（含曲线叠加）
                   ⇒ 若曲线此刻把参数写成 0 ⇒ cur=0 ⇒ 基准被污染
                   ```
                   ## 实测（S583 插桩）：put dxbz4=**0**（期望 1）
                   ## 修法：取 paramExec 的目标值，无则退回 start_value */
                let cur=(typeof r.start_value==='number')?r.start_value:0;
                try{
                  const _pv=(typeof window.__l2PinsOf==='function')? window.__l2PinsOf():null;
                  if(_pv && _pv[tgt]!==undefined && isFinite(+_pv[tgt])) cur=+_pv[tgt];
                }catch(e){}
                v=cur+val;
              }else{"""
    t = t[:idx] + NEW3 + t[end + len('              }else{'):]

    io.open(P, 'w', encoding='utf-8', newline='').write(t.replace('\n', nl))
    print('OK 已恢复 HEAD + 重放 S583/S584')
    return 0


if __name__ == '__main__':
    sys.exit(main())
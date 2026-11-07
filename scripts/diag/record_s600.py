#!/usr/bin/env python3
"""S600 写入 §573-§599：本轮最重要的方法论发现 —— 我的统计方法错 & 缺陷与正确行为耦合。

按 AGENTS.md：脚本在 scripts/diag/ ⇒ 仓库根上退**三级**。
"""
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))

SECTION = '''
## §573-§599. 🔴🔴 本轮最重要的两条方法论教训（比修好任何 bug 都值钱）（2026-11-08）

### 一、§573 我的「非注释引用」统计方法有**严重缺陷**，导致误判「实现不存在」

```
❌ 我用的方法（逐行前缀过滤）：
    s = l.strip()
    if s.startswith('//') or s.startswith('*') or s.startswith('/*'): continue
⇒ 两个致命缺陷：
  ① `/* */` **块内**的纯文本注释行（不以 * 或 // 开头）被误判成"代码"
  ② **代码块内**以 `*` 开头的行被误判成"注释"
⇒ 必须跟踪**注释块状态**，不能只看行首

✅ 修正后（`scan_code_layer_v2.py`，状态机剥离 /* */ 与 //）：
   listener_data       代码层 **4 处**（L2737/2924/2925）  ← 我说 0 ❌
   state_type          代码层 **1 处**                     ← 我说"4 处全是注释" ❌
   _zoneStateFor       代码层 **2 处**（L2657/7625）        ← 我说"连定义都被注释" ❌
   _truthStateFor      代码层 **9 处**                      ← 我说"19 处全是注释" ❌
   _listenerApplyFor   代码层 **7 处**（定义 L2889 + 5 调用点） ← 我完全没提到 ❌
   listenerChange      代码层 **0 处**                      ← 只有这一项说对了

⇒ 我据此得出「listener_data.change 产品里完全未实现」，并**新写了一份重复实现**
⇒ 若没被审核拦住，会造成：① 双写（同一行写两次）② 只支持通道 1（丢 2/3）
```

### 二、§574-§584 顺着「有调用点」往下验，发现原实现的**三处真缺陷**

```
审核纠正「原实现存在」后，我没停在"存在"，而是验了调用链末端：

缺陷 1（S583）：`execL` 被当函数调用 ⇒ TypeError
  L2894 `const execL=(window.__l2ParamExecRef && window.__l2ParamExecRef())||null;`
  L8627 `window.__l2ParamExecRef=()=>paramExec;`    ← 返回**对象**
  L2957 `execL(tgt, v, prio)`                      ← 当**函数**调用
  ⇒ 插桩证据（__l2LADbgArr）：
      "match param=dxbz4 hit=touchdrag3 val=1"        ← 匹配完全正确
      "put-fail:TypeError: execL is not a function"   ← 写入时炸
      "done n=0"
  ⇒ 被 `catch(e){}` 静默吞掉 ⇒ n 恒 0 ⇒ **"命中但写不进"**

缺陷 2（S584）：`mode===1` 的基准取错量
  原：`cur = coreL.getParameterValueByIndex(tgt)`   ← **渲染值**（含曲线叠加）
  真源（live2ddrag.lua:147-148）：
      `if slot16 == uv0 then slot20 = slot0.parameterTargetValue + slot18 end`
  ⇒ 基准是 **parameterTargetValue**（目标值）
  ⇒ 实测 put dxbz4=**0**（期望 1）

缺陷 3（S586 定位）：通道 1 被 `if(idleSet.has(g))` 包住
  ⇒ `touch_drag3` 等**非待机组**永远收不到 PLAY 事件
  ⇒ 而真源注释自己写「ON_ACTION_PLAY = 1 ← 动作播放 ★ **每次 play 都发**」
```

### 三、🔴🔴 §585-§599 最重要的一条：**修好这三个缺陷，反而让 WF-16 三步变红**

```
【v10（HEAD，change 路径因 execL 缺陷从未写入）】
  touch_idle11 → ButtHeart1 由**曲线** 0→12 平滑渐升
  +3s opacity=**1** ⇒ 心形可见
  ⇒ **WF-16 19 步全绿**

【v13（修好 execL + mode===1 基准 + 通道1位置）】
  touch_idle11 → change 的 mode=2 绝对写把值**立即置 12**
  随后回落到 3.81 ⇒ opacity 恒 **0** ⇒ 心形**看不见**
  ⇒ **第 4/9/15 步红**

⇒ **原实现的 execL 缺陷意外地保护了曲线！**
```

**架构级根因（这是最深的一层）：**
```
真源（live2ddrag.lua:820-830）：
    setTargetValue(12)              ← 写**目标值**
    每帧：parameterValue 平滑追踪 target
    ⇒ **目标值与渲染值分离** ⇒ 写入后渲染值自己渐近

产品 paramExec：
    put(pid, v, prio) ⇒ cells[pid]={val:v}
    commit(core) ⇒ `setParameterValue(pid, v)`   ← **每帧覆盖渲染值**
    ⇒ **没有"目标/渲染"两层**
    ⇒ change 写入 = 每帧抹掉曲线渐显
```

**⇒ 结论：`execL` 缺陷不是根因，`paramExec` 缺平滑层才是根因。
   `execL` 只是「让这个缺口显形」。**

### 四、处置（S599）

```
git checkout HEAD -- gallery_src/index.html      ⇒ 完全回退到 v10
⇒ change 路径回到「因缺陷而不写入」状态 ⇒ 曲线正常工作

只保留**不触及曲线交互**的诊断脚本：
  scan_code_layer_v2.py / diag_origin_impl.py / verify_origin_delayed.py /
  who_writes.py / diag_smooth_gap.py / measure_buttheart.py 等

未提交的 S583/S584/S586/S588/S597 全部丢弃（它们的结论已记进本文档）
```

### 五、⇒ 判据（已进技能，四条，全部来自本轮真实事故）

```
① **统计"代码层引用"必须跟踪注释块状态，不能只看行首前缀**
   （块内纯文本注释会被误判成代码；代码内 `*` 开头会被误判成注释）
   ⇒ 一个错误的计数会导致错误的重大改动（我据此新写了重复实现）

② **"有调用点" ≠ "功能生效"**
   必须验调用链**末端**是否真的产生可观测副作用
   （`_listenerApplyFor` 有 5 个调用点，但 `execL(...)` 每次抛 TypeError 被吞）

③ **修缺陷前先问：这个缺陷是否正在"意外地保护"别的正确行为**
   本轮实例：`execL` 抛错 ⇒ change 不写入 ⇒ 曲线正常 ⇒ 19 步绿
   修好 execL ⇒ change 写入 ⇒ 与曲线冲突 ⇒ 9/15 红
   ⇒ 判据：修一个缺陷后**必须跑全量回归**，红项要反问"是不是缺陷在保护它"

④ **"目标值 vs 渲染值"是两套语义，不能混用**
   真源 `setTargetValue` 写目标、`parameterValue` 平滑追踪；
   产品 `paramExec` 只有"每帧覆盖渲染值"一层
   ⇒ 任何"写目标后让平滑接管"的真源行为，在当前架构下**都会抹掉曲线**
   ⇒ 补平滑层是**独立架构任务**（会触及所有参数写入路径）
```

'''
def main():
    target = os.path.join(ROOT, 'docs', 'TROUBLESHOOTING.md')
    with open(target, encoding='utf-8', newline='') as f:
        raw = f.read()
    crlf = '\r\n' in raw
    text = raw.replace('\r\n', '\n')
    if '## §573-§599' in text:
        print('已存在')
        return 0
    text = text.rstrip('\n') + '\n' + SECTION
    if crlf:
        text = text.replace('\n', '\r\n')
    with open(target, 'w', encoding='utf-8', newline='') as f:
        f.write(text)
    print('已追加 §573-§599')
    return 0


if __name__ == '__main__':
    sys.exit(main())
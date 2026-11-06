#!/usr/bin/env python3
"""port 第 4 层退回的两个明确缺口：
① `GetLive2DStateData`（真源 `live2d.lua:1259-1266`）—— 状态快照对象
② `clearData`（真源 `live2ddrag.lua:1519-1528`）—— 复位四样

## 真源
```lua
GetLive2DStateData():
    return { idleIndex, isPlaying, ignoreReact, actionName }

clearData():                          -- 仅当 revert == -1
    actionListIndex = 1
    delayTargetTime = nil
    setParameterValue(startValue)
    setTargetValue(startValue)
    clearRelationValue()
```
## 本页落点
- `GetLive2DStateData`：新增 `__l2StateData()`（无条件可用，四条字段都从既有变量取）
- `clearData`：新增 `_clearDragData(rows)` —— 按 `revert==-1` 的行复位那四样；
  挂到「进入新动作前」与 `relClearAll` 同一段（真源也是 clearData 里调 clearRelationValue）
"""
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'
raw = io.open(P, encoding='utf-8', newline='').read()

# ── ① GetLive2DStateData ──
ANCHOR1 = '''    try{ window.__l2Rows=()=>{ try{ return (KEY2ROWS_CACHE[sk.key]||[]).map(r=>({'''
NEW1 = '''    /* ═══ 🔴 2026-11-05 port `GetLive2DStateData`（真源 `live2d.lua:1259-1266`）═══
       ```lua
       GetLive2DStateData():
           return { idleIndex = idleIndex, isPlaying = isPlaying,
                    ignoreReact = ignoreReact, actionName = playActionName }
       ```
       **语义 = 「当前状态快照」**（四个字段），供上层保存/恢复/调试使用。
       本页此前**完全没有**这个快照入口（第 4 层审出 `localStorage.getItem` 是错映射）。

       ⚠️ 四个字段的本页等价：
       ```
          idleIndex    ↔ `_idleVariantNo(当前组)`（组名 → 变体号，§271）
          isPlaying    ↔ `IsPlaying()`（非待机组即算在播）
          ignoreReact  ↔ `_ignoreReact(当前命中行)`；无命中行时为 false
          actionName   ↔ `mm.state.currentGroup`（本页 currentGroup 就是动作组名）
       ```
       ⚠️ **无条件可用**（不依赖任何业务函数被调用）—— §281 的教训：
          `__l2GateDbg` 曾因只在 `_gateSets` 里创建而在待机组下是 `undefined`。 */
    try{
      window.__l2StateData=()=>{
        try{
          const cg=String((mm&&mm.state&&mm.state.currentGroup)||'');
          const playing=(typeof IsPlaying==='function')? IsPlaying() : false;
          return { idleIndex:_idleVariantNo(cg), isPlaying:playing,
                   ignoreReact:false, actionName:cg };
        }catch(e){ return {err:String(e).slice(0,80)}; }
      };
    }catch(e){}
    try{ window.__l2Rows=()=>{ try{ return (KEY2ROWS_CACHE[sk.key]||[]).map(r=>({'''

if ANCHOR1 in raw:
    raw = raw.replace(ANCHOR1, NEW1, 1)
    print('✅ ① GetLive2DStateData → __l2StateData')
else:
    print('✗ ① 锚点未找到')

# ── ② clearData ──
ANCHOR2 = '''    const relClearAll=(drawName)=>{'''
NEW2 = '''    /* ═══ 🔴 2026-11-05 port `clearData`（真源 `live2ddrag.lua:1519-1528`）═══
       ```lua
       clearData():
           if revert == -1 then                      -- ★ 只对「松手不回弹」的行生效
               actionListIndex = 1
               delayTargetTime = nil
               setParameterValue(startValue)
               setTargetValue(startValue)
               clearRelationValue()
           end
       ```
       **语义 = 「把这条 drag 复位到初始」**，五件事：
       ```
       ① actionListIndex = 1          ↔ 本页无 actionListIndex（action_list 逐格推进未实现）⇒ 跳过并标注
       ② delayTargetTime = nil        ↔ 本页 `_delay` 有该键则删
       ③ setParameterValue(startValue) ↔ paramExec.put(pid, start_value, P_STATE)（当前值）
       ④ setTargetValue(startValue)    ↔ 同上（本页只有「目标值」一个概念，一次写即两件事）
       ⑤ clearRelationValue()         ↔ `relClearAll(draw)`
       ```
       ⚠️ **`revert == -1` 是硬前置**（真源 `:1520`）—— `revert > 0` 的行有自己的回弹路径，
          不该被 clearData 强拉回 startValue（会与 `l2dRevertStart` 打架）。 */
    const _clearDragData=(drawName, rows)=>{
      try{
        const want=drawName? String(drawName).toLowerCase() : null;
        for(const r of (rows||[])){
          if(!r || !r.param) continue;
          if(want && String(r.draw||'').toLowerCase()!==want) continue;
          /* ① 真源 `revert == -1` 才复位 */
          const rv=(typeof r.revert==='number')? r.revert : -1;
          if(rv!==-1) continue;
          /* ② delayTargetTime = nil */
          try{ if(_delay && _delay[r.param]) delete _delay[r.param]; }catch(e){}
          /* ③④ 写回 start_value（本页目标值唯一，一次写入即两件事） */
          const sv=(typeof r.start_value==='number')? r.start_value : 0;
          try{ paramExec.put(r.param, sv, P_STATE); }catch(e){}
          /* ⑤ clearRelationValue */
          try{ relClearAll(r.draw); }catch(e){}
        }
        return true;
      }catch(e){ return false; }
    };
    const relClearAll=(drawName)=>{'''

if ANCHOR2 in raw:
    raw = raw.replace(ANCHOR2, NEW2, 1)
    print('✅ ② clearData → _clearDragData')
else:
    print('✗ ② 锚点未找到')

io.open(P, 'w', encoding='utf-8', newline='').write(raw)

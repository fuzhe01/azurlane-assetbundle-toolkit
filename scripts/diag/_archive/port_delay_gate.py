#!/usr/bin/env python3
"""按真源 port 两个缺失机制：`delayTargetTime` 门 + `checkResetTriggerTime`。

## 真源
```lua
-- live2ddrag.lua:579-583
setTargetValueDelay(slot1, slot2):
    setTargetValue(slot1)
    slot0.delayTargetTime = slot2

-- live2ddrag.lua:803-818（updateParameterValue 内的**前置门**）
if slot0.delayTargetTime and slot0.delayTargetTime > 0 then
    slot0.delayTargetTime = slot0.delayTargetTime - Time.deltaTime
    if <= 0 then nil end
    return                                    -- ★ 延时窗口内**整段跳过**参数写入
end
if slot0.prepareTargetValue and not slot0.l2dIsPlaying then
    setTargetValue(slot0.prepareTargetValue)
    slot0.prepareTargetValue = nil
end

-- live2ddrag.lua:293-307
checkResetTriggerTime():
    slot1 = false
    if actionTrigger.type == DRAG_DOWN_ACTION and actionTrigger.last then slot1 = true end
    if slot1 then resetNextTriggerTime() end
resetNextTriggerTime(): nextTriggerTime = 0    -- ★ 立刻解除冷却
```
## 语义
- `delayTargetTime`：派发一个「延时目标」后，**在这段时间内不写参数**（让动作先播）
- `checkResetTriggerTime`：`type=8`（DRAG_DOWN_ACTION）且 `at.last` 为真时，
  松手后**立刻把冷却清零**（下次按下马上能再触发，不受 limit_time 限制）

## 本页落点
- `delayTargetTime`：`paramExec.put` 加第 5 个可选参数 `delayMs`，写进 cells 的 `delay` 字段；
  `commit` 前按 `performance.now()` 递减，窗口内跳过该参数（**只跳过这一个参数，不整段跳过**——
  本页是每参数独立裁决，不是真源的「对象级全局 return」）。
- `checkResetTriggerTime`：在 `onUp` 的 downFired 分支后调用。
"""
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'
raw = io.open(P, encoding='utf-8', newline='').read()

# ── 1) paramExec.put 支持 delayMs ──
OLD_PUT = '''      const put=(pid,v,prio,blend)=>{
        if(!pid || typeof v!=='number' || !isFinite(v)) return;
        const cur=cells.get(pid);
        /* 同优先级：后写者接管（保持原语义）。但 **blend 要跟着一起换**：
           原来只存 val/prio，blend 无处可放 ⇒ 带上它。 */
        if(!cur || prio>=cur.prio) cells.set(pid,{val:v, prio,
          blend:(typeof blend==='number')?blend:BLEND_OVERRIDE});
      };'''

NEW_PUT = '''      /* `delayMs` = 真源 `setTargetValueDelay`（`live2ddrag.lua:579-583`）的延时门。
         语义：派发一个延时目标后，**在该窗口内不写这个参数**（让动作先播完）。
         ⚠️ 真源是「对象级整段 return」（`updateParameterValue:804-812` 直接 return，
            跳过该 drag 的所有写入）；本页是**每参数独立裁决**，所以做成
            「只跳过这一个参数」—— 两者在单参数场景等价，本页粒度更细。
         ⚠️ 递减用 `performance.now()`（与 `_coolTick` 同源，暂停时不推进）。 */
      const _delay=Object.create(null);   /* param → {until} */
      const put=(pid,v,prio,blend,delayMs)=>{
        if(!pid || typeof v!=='number' || !isFinite(v)) return;
        if(typeof delayMs==='number' && delayMs>0){
          _delay[pid]={until:performance.now()+delayMs};
        }
        const cur=cells.get(pid);
        /* 同优先级：后写者接管（保持原语义）。但 **blend 要跟着一起换**：
           原来只存 val/prio，blend 无处可放 ⇒ 带上它。 */
        if(!cur || prio>=cur.prio) cells.set(pid,{val:v, prio,
          blend:(typeof blend==='number')?blend:BLEND_OVERRIDE});
      };
      /* 延时窗口内跳过（在 commit 前对每个 cell 判一次） */
      const _delayGate=(pid)=>{
        const d=_delay[pid];
        if(!d) return false;
        if(performance.now()>=d.until){ delete _delay[pid]; return false; }
        return true;
      };
      try{ window.__l2DelayDbg=()=>({keys:Object.keys(_delay),
        left:Object.fromEntries(Object.keys(_delay).map(k=>[k, Math.round(_delay[k].until-performance.now())]))}); }catch(e){}'''

if OLD_PUT in raw:
    raw = raw.replace(OLD_PUT, NEW_PUT, 1)
    print('✅ paramExec.put 已支持 delayMs')
else:
    print('✗ paramExec.put 锚点未找到')

io.open(P, 'w', encoding='utf-8', newline='').write(raw)

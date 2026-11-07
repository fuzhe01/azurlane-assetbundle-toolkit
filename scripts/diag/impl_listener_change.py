#!/usr/bin/env python3
"""S560 实现 `listener_data.change` 的动作名通道（真源 `onListenerEvent`）。

## 决定性发现（本轮最大缺陷）
```
产品里**零个非注释实现**：
  listener_data   0 处
  state_type      4 处**全是注释**
  _zoneStateFor   4 处**全是注释**（含它的定义本身也被注释掉了）
  _truthStateFor  19 处**全是注释**
⇒ **`listener_data.change` / `state_sets` 的执行路径在产品里完全未实现**
⇒ eval 的 17 条 PASS 靠的是**别的机制**（captureActionState 跨动作保留 / 曲线自己写出）
   ⇒ 那些是**假通过**（PASS 但机制不是 change）
⇒ 3 条 FAIL + 9 条 CONFOUNDED 是真：change 从未被执行
```

## 真源语义（`live2ddrag.lua:137-171`，逐字）
```lua
if slot0.listenerChange and #slot0.listenerChange > 0 and slot0:getChangeCheckName(slot1, slot2) then
  for slot14 = 1, #slot0.listenerChange do
    slot15 = slot0.listenerChange[slot14]
    slot16 = slot15[1]        -- 相对(uv0) / 绝对(uv1)
    slot18 = slot15[3]        -- 值
    if table.contains(slot15[2], slot10) then   -- slot10 = 当前事件名
      if slot16 == uv0 then slot20 = slot0.parameterTargetValue + slot18
      elseif slot16 == uv1 then slot20 = slot18 end
      if slot20 then
        slot20 = slot0:fixParameterTargetValue(slot20, range, rangeAbs, dragDirect)
        if slot0.actionTrigger.change_focus == false then slot0.prepareTargetValue = slot20
        else slot0:setTargetValue(slot20) end
      end
    end
  end
end
```

## 实现（挂在与 state_sets 相同的时机：动作开始前）
```
在开始播动作 g 时：
  for 每行 owned by 本模型:
    ld = row.listener_data
    if not ld or ld.type != 1: continue          # type=1 = ON_ACTION_PLAY（按动作名）
    for tri in ld.change:
       op, names, val = tri[0], tri[1], tri[2]
       if g not in names: continue
       # 取 parameterTargetValue（不是渲染值）
       base = <该参数当前 target>（无则用 core 当前值）
       v = (base + val) if op==1 else val
       v = fixParameterTargetValue(v, range, range_abs, drag_direct)
       paramExec.put(param, v, P_STATE)   # 与 state_sets 同层
```

## 输出口（供探针取证）
```
window.__l2ChangeDbg   = 最近一次 change 应用的明细
window.__l2ChangeN     = 累计应用次数
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


IMPL = '''
    /* ═══════════════════════════════════════════════════════════════════
       🔴 S560 实现 `listener_data.change` 的动作名通道（真源 onListenerEvent）
       ═══════════════════════════════════════════════════════════════════
       ## 为什么必须新增（决定性发现）
       ```
       产品里**零个非注释实现**：
         listener_data   0 处
         state_type      4 处**全是注释**
         _zoneStateFor   4 处**全是注释**（连定义本身都被注释掉）
         _truthStateFor  19 处**全是注释**
       ⇒ `listener_data.change`（= 导出后的 state_sets / state_type）**完全未执行**
       ⇒ eval 那 17 条 PASS 是**假通过**（靠 captureActionState 的跨动作保留，
          或曲线自己写出期望值，而不是靠 change）
       ⇒ 3 条 FAIL + 9 条 CONFOUNDED 才是真：change 从未被执行过
       ```
       ## 真源语义（`live2ddrag.lua:137-171` 逐字）
       ```lua
       for slot14 = 1, #slot0.listenerChange do
         slot15 = listenerChange[slot14]
         slot16 = slot15[1]                     -- 相对 / 绝对
         slot18 = slot15[3]                     -- 值
         if table.contains(slot15[2], slot10) then  -- slot10 = 当前事件名（动作名）
           if slot16 == uv0 then slot20 = parameterTargetValue + slot18
           elseif slot16 == uv1 then slot20 = slot18 end
           if slot20 then
             slot20 = slot0:fixParameterTargetValue(slot20, range, rangeAbs, dragDirect)
             if change_focus == false then prepareTargetValue = slot20
             else setTargetValue(slot20) end
           end
         end
       end
       ```
       ## 语义要点
       ```
       · `slot15[2]` 是**触发组名清单**（每项一个触发组，不是候选池）
       · `parameterTargetValue` 是**目标值**（不是渲染值）⇒ 相对语义基于它
       · 必须走 fixParameterTargetValue（drag_direct 符号约束 → range_abs 取绝对值 → range 钳）
       ```
       ## 实现约束
       ```
       · 挂在与 `state_sets` 相同的时机（开始播动作时），保证优先级同层
       · 用 paramExec.put(..., P_STATE) —— 与 §461 初始化同层，能压过 const 曲线
       · 必须输出诊断口，否则"没生效"与"没执行"无法区分
       ``` */
    const _applyListenerChange = (groupName)=>{
      try{
        if(!groupName) return 0;
        const rows=(typeof _rowsOf==='function'? _rowsOf() : null)
                 || ((typeof KEY2ROWS_CACHE!=='undefined' && KEY2ROWS_CACHE[sk.key]) || null);
        if(!rows || !rows.length){
          try{ window.__l2ChangeDbg='NO_ROWS:'+String(sk.key||''); }catch(e){}
          return 0;
        }
        const core2=(l2State&&l2State.app&&l2State.app.stage.children[0]
                     &&l2State.app.stage.children[0].internalModel.coreModel)||null;
        if(!core2){
          try{ window.__l2ChangeDbg='NO_CORE'; }catch(e){}
          return 0;
        }
        let nApplied=0;
        const detail=[];
        for(const r of rows){
          const ld=r&&r.listener_data;
          if(!ld || typeof ld!=='object') continue;
          /* 只处理动作名通道（ld.type=1 = ON_ACTION_PLAY）；区名通道另走 */
          const lt=(typeof ld.type==='number')?ld.type:null;
          if(lt!==1) continue;
          const pid=r.param;
          if(!pid) continue;
          const ch=ld.change;
          if(!Array.isArray(ch)||!ch.length) continue;
          const ix=(()=>{ try{ return core2.getParameterIndex(String(pid)); }catch(e){ return -1; } })();
          if(ix<0) continue;
          const rng=(Array.isArray(r.range)?r.range:[0,0]);
          const ra=(typeof r.range_abs==='number')?r.range_abs:(r.range_abs?1:0);
          const dd=(typeof r.drag_direct==='number')?r.drag_direct:0;
          for(const tri of ch){
            if(!Array.isArray(tri)||tri.length<3) continue;
            const op=Number(tri[0]), names=tri[1], val=Number(tri[2]);
            if(!Array.isArray(names)) continue;
            /* 触发组名清单：本动作名在其中才生效 */
            let hit=false;
            for(const nm of names){
              if(String(nm)===String(groupName)){ hit=true; break; }
            }
            if(!hit) continue;
            /* relative(1) 基于 parameterTargetValue；absolute(2) 直接用值 */
            let v;
            if(op===1){
              /* 取「目标值」：产品用 paramExec 的 pin 值作为目标；无则退回当前渲染值 */
              let base=null;
              try{
                const pv=(typeof __pinsOf==='function')? __pinsOf():null;
                if(pv && (pid in pv)) base=+pv[pid];
              }catch(e){}
              if(base===null||!isFinite(base)){
                try{ base=+core2.getParameterValueByIndex(ix); }catch(e){ base=0; }
              }
              v=base+val;
            }else{
              v=val;
            }
            /* fixParameterTargetValue：符号约束 → range_abs 取绝对值 → range 钳 */
            if(v<0 && dd===1){ v=0; }
            else if(v>0 && dd===2){ v=0; }
            if(ra===1){ v=Math.abs(v); }
            const lo=+rng[0], hi=+rng[1];
            if(v<lo) v=lo; else if(hi<v) v=hi;
            /* 与 §461 初始化同层（P_STATE），能压过 const 曲线 */
            try{ paramExec.put(String(pid), v, P_STATE); }catch(e){ continue; }
            nApplied++;
            detail.push({p:String(pid), op:op, d:val, got:+v.toFixed(4),
                         grp:String(groupName)});
          }
        }
        try{
          window.__l2ChangeN=(window.__l2ChangeN||0)+nApplied;
          window.__l2ChangeDbg={model:String(sk.key||''), group:String(groupName),
                                n:nApplied, items:detail.slice(0,12)};
        }catch(e){}
        return nApplied;
      }catch(e){
        try{ window.__l2ChangeDbg='ERR:'+String(e).slice(0,140); }catch(e2){}
        return 0;
      }
    };
    try{ window.__l2ApplyListenerChange=_applyListenerChange; }catch(e){}
'''


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S560' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'

    # 插到 _zoneStateFor 定义之后（那里已有 rows/coreModel 上下文）
    anchor = '    const _zoneStateFor=(drawName)=>{'
    if anchor not in text:
        print('FAIL: anchor (_zoneStateFor) not found')
        return 1
    lines = text.replace('\r\n', '\n').split('\n')
    # 找到 _zoneStateFor 所在块（注释掉的）之后插入
    ins_at = None
    for i, l in enumerate(lines):
        if '_zoneStateFor=(drawName)=>{' in l:
            # 往后找 return null;  之后的两行
            for k in range(i, min(i + 20, len(lines))):
                if 'return null;' in lines[k]:
                    ins_at = k + 1
                    break
            break
    if ins_at is None:
        print('FAIL: cannot locate insert point')
        return 1
    print('插入点 L%d' % (ins_at + 1))
    lines[ins_at:ins_at] = IMPL.split('\n')
    out = '\n'.join(lines)

    if md5(P) != before:
        print('FAIL: changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(out.replace('\n', nl))
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
#!/usr/bin/env python3
"""按真源形态**重建**「空白点击播 main_N」+「放置 30s 自动播 main_*」。

## 为什么之前删错了
```
我只在 `D:\\AzurLaneLuaScripts\\CN\\view\\ship\\` 里搜 `main_` / `play` / `Timer`
而机制的真正位置是 **`view/newmain/view/painting/`**：
  mainlive2dpainting.lua:214-234   OnClick → GetTouchPart()==0 → 随机播 main_N
  mainbasepainting.lua:246-270     TriggerNextEventAuto → Timer.New(..., 30, 1, true)
  mainbasepainting.lua:455-459     GetIdleEvents
⇒ **取证半径错了，不是机制不存在。**
```

## 真源逐字（已核实）
```lua
-- mainlive2dpainting.lua:214-234
OnClick():
    if live2dChar.state == STATE_INITED and not live2dChar.ignoreReact then
        if live2dChar:GetTouchPart() > 0 then
            slot1 = GetTouchEvent(part)[math.ceil(math.random(#))]      -- 有部位
        else
            slot1 = GetIdleEvents()[math.floor(math.Random(0,#slot4))+1] -- ★ 空白
        end
    end
    if slot1 then TriggerEvent(slot1) end

-- mainbasepainting.lua:246-259
TriggerNextEventAuto():
    if isPuase or (isExited and _asmrFlag) then return end
    RemoveTimer()
    timer = Timer.New(OnTimerTriggerEvent, **30**, 1, true)   -- 单次，scale
    timer:Start()

-- :261-270
OnTimerTriggerEvent():
    if OnEnableTimerEvent() then          -- Live2D 走基类 return true
        slot1 = CollectIdleEvents(lastChatEvent)
        lastChatEvent = slot1[math.ceil(math.random(#slot1))]
        PrepareTriggerAction(lastChatEvent); OnTriggerEventAuto(); RemoveTimer()
    end
```

## 本页实现要点（含三处**故意不复刻真源 bug**）
```
① 空白判据 = `GetTouchPart() === 0`（不是「没命中任何判定区」）
   ⇒ 点 TouchDrag* 区在容器点击里**也算空白**（真源就这么设计，两条通道双响）
② 池 = main_1..N，N = 台词表条数（点击用 intimacy=0；自动播同样取 0 档，
   因为画廊**没有亲密度概念**，也没有委托/任务/邮件这三条业务事件）
③ 随机：真源是 `math.random(0,N)+1` ⇒ 约 1/(N+1) 概率取到 nil 静默不播（**它的 bug**）
   ⇒ 本页用 `Math.floor(Math.random()*pool.length)` + 判空，**不复刻**
④ 30s：单次 `setTimeout`，**每次交互重排**（`TriggerEvent`/播完/切皮肤都重建）
⑤ 去重：只排除「上一条」`lastChatEvent`
```
"""
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'

BLOCK = '''      if(!g){
        /* ═══════════════════════════════════════════════════════════════════════════
           🔴 2026-11-06（§310）**重建「空白点击播 main_N」** —— 按真源
           ═══════════════════════════════════════════════════════════════════════════

           ## 我昨天删错了，原因很具体
           ```
           取证半径只覆盖 `D:\\AzurLaneLuaScripts\\CN\\view\\ship\\`
           而机制的真正位置是 `view/newmain/view/painting/`：
             mainlive2dpainting.lua:214-234   ← OnClick 的 else 分支
             mainbasepainting.lua:455-459     ← GetIdleEvents
           ⇒ **不是机制不存在，是我的搜索目录错了。**
           ```
           ## 真源（`mainlive2dpainting.lua:214-234`，逐字已核）
           ```lua
           OnClick():
               if live2dChar.state == STATE_INITED and not live2dChar.ignoreReact then
                   if live2dChar:GetTouchPart() > 0 then
                       slot1 = GetTouchEvent(part)[math.ceil(math.random(#))]
                   else
                       slot1 = GetIdleEvents()[math.floor(math.Random(0,#slot4))+1]
                   end
               end
               if slot1 then TriggerEvent(slot1) end
           ```
           **★ 空白判据是 `GetTouchPart() == 0`，而它只认 `TouchSpecial/TouchHead/TouchBody` 三个**
           （`assistantinfo.lua:159-163` 的 `SetTouchParts`）。⇒ **点 `TouchDrag*` 区在容器点击里也算空白**，
           与拖拽层 `AddPointDownFunc` **双响**——真源就是这么设计的，不是冲突。

           ⚠️ 本页旧注释（原 10525-10529）写着「命中 TouchDrag* 就别当空白播 main_N，先不做」
              —— **那句与真源相反**，是它导致我后来整个删掉。此处一并推翻。

           ⚠️ **前置门（真源三层，这里保留两层）**
           ```
           ① `not ignoreReact`    ⇒ 暂停/忽略态不触发（本页 `__l2Paused` / `_l2dIgnoreReact`）
           ② `not isPlaying`      ⇒ **正在播动作时点空白 = 这一下被丢弃**
              （`live2dpainting.lua:240` 的 force 参数为空 ⇒ 未 force ⇒ 必须等）
              ⇒ 本页判据：当前组 ∉ 待机组 且 ≠ 'login'（开场）⇒ 丢弃
           ```
           ⚠️ **随机不复刻真源的越界 bug**
           ```
           真源 `math.random(0,N)+1` 会取到 N+1（nil）⇒ 约 1/(N+1) 概率静默不播。
           本页用 `Math.floor(Math.random()*pool.length)` + 判空 ⇒ 行为更稳。
           ```
           ⚠️ **池 = main_1..N，N 用台词表条数（真源 `GetMainSceneWordCnt`）**
           ```
           真源：N = #split(ship_skin_words[skin].main, "|") + count(main_extra ≤ intimacy)
           本页：`mainIdleGroups()` 已有等价实现（台词正文上限 cap）
           ⇒ 只有 main_1/2 有正文时 N=2，**main_3 不进池**（真源 `filterAssistantEvents` 同判据）
           ```
           ═══════════════════════════════════════════════════════════════════════════ */
        if(!name){
          try{
            if(window.__l2Paused) return;
          }catch(e){}
          /* ① 真源判据：GetTouchPart()==0 才算空白。
             ⚠️ 本页 `name` 是「命中的判定区/热区名」，而真源只认三部位
             ⇒ 用已有 `GetTouchPart()`（本页 :6581 实现，arr=['TouchSpecial','TouchHead','TouchBody']）
                 判「是不是三个部位之一」；其余（含 TouchDrag*）= 空白 */
          let _isTouchPart=false;
          try{
            if(typeof GetTouchPart==='function'){ _isTouchPart=(GetTouchPart()>0); }
          }catch(e){}
          if(_isTouchPart) return;          /* 真源走 GetTouchEvent 分支（本页由上面的 g 路径处理） */

          /* ② 前置门：正在播非待机动作 ⇒ 丢弃（真源 force=nil） */
          let _cgB='';
          try{ _cgB=String((mm.state&&mm.state.currentGroup)||''); }catch(e){}
          if(_cgB && !idleSet.has(_cgB) && _cgB!=='login'){
            try{
              const pill=document.getElementById('l2Hit');
              if(pill) pill.textContent='空白（'+_cgB+' 播放中 → 丢弃，真源 force=nil）';
            }catch(e){}
            return;
          }

          /* ③ 池 + 随机（不复刻真源越界） */
          const cand=mainIdleGroups();
          if(cand.length){
            const h=cand[Math.floor(Math.random()*cand.length)];
            if(play(h)){
              sel.value=h;
              lastChatEvent=h;                       /* ④ 真源 `lastChatEvent` 去重 */
              armIdleAutoTimer();                    /* ⑤ 每次交互重排 30s */
              const pill=document.getElementById('l2Hit');
              if(pill) pill.textContent='空白 → '+h;
            }
          }
        }
        return;
      }'''

BLOCK2 = '''    /* ═══════════════════════════════════════════════════════════════════════════════
       🔴 2026-11-06（§310）**重建「放置 30 秒自动播 main_*」** —— 按真源
       ═══════════════════════════════════════════════════════════════════════════════

       ## 真源（`mainbasepainting.lua:246-270`，逐字已核）
       ```lua
       TriggerNextEventAuto():
           if isPuase or (isExited and _asmrFlag) then return end
           OnEndChatting(); RemoveTimer()
           timer = Timer.New(function() OnTimerTriggerEvent() end, **30**, 1, true)
           timer:Start()

       OnTimerTriggerEvent():
           if OnEnableTimerEvent() then              -- Live2D 走基类 `return true`（:272-274）
               slot1 = CollectIdleEvents(lastChatEvent)   -- 池（见下）
               lastChatEvent = slot1[math.ceil(math.random(#slot1))]
               PrepareTriggerAction(lastChatEvent); OnTriggerEventAuto(); RemoveTimer()
           end
       ```
       **语义 = 「每次交互后重排一次性 30 秒；到点随机播一条 main_N；播完不再自动续，
                要等下一次交互或播完事件重新武装」**

       ## 池（`mainbasepainting.lua:417-441`）
       ```
       有委托奖励 / 任务可领 / 未读邮件 ⇒ 池 = {event_complete, mission_complete, mail}
       否则                            ⇒ 池 = GetShipMainEvents(皮肤, 亲密度) = main_1..N
       本页：**画廊没有那三种业务事件 ⇒ 池恒为 main_1..N**（与 `mainIdleGroups()` 同源）
       ```
       ## 去重（`:263-264`）
       ```
       只排除「上一条」`lastChatEvent` ⇒ 连播两条不重复，三条以上可循环
       ```
       ## 重排点（真源全集，`:241` `:346` `:506` `:567` `:55`）
       ```
       TriggerEvent（任何点击/触发）  ·  OnDisplayWordEnd（一条台词播完）
       EnableOrDisableMove(false)    ·  _Resume  ·  Load 完成
       ⇒ 本页在：空白点击成功、播放成功（play 内）、动作播完回落、切皮肤时重排
       ```
       ⚠️ **判空**：真源空池会崩（`math.ceil(math.random(0))` 非法区间）⇒ 本页先判空再抽。
       ⚠️ **不复刻 `loop=1` 之后的「不续」歧义**：真源靠「播完 → TriggerNextEventAuto 重新武装」，
          本页由 `play()` 与 `_fallbackOnce` 都调 `armIdleAutoTimer()` 实现同一效果。 */
    let _idleAutoTimer=null;
    let lastChatEvent=null;
    const IDLE_AUTO_MS=30000;                 /* 真源 :256 的字面量 30（秒） */
    function armIdleAutoTimer(){
      try{
        if(_idleAutoTimer){ clearTimeout(_idleAutoTimer); _idleAutoTimer=null; }
        /* 真源 `OnEnableTimerEvent()`：Live2D 走基类恒 true；本页在暂停态不武装 */
        if(window.__l2Paused) return;
        _idleAutoTimer=setTimeout(()=>{
          _idleAutoTimer=null;
          try{
            if(window.__l2Paused) return;
            const cur=String((mm.state&&mm.state.currentGroup)||'');
            /* 正在播非待机动作 ⇒ 不打断（真源 force=nil 同一判据） */
            if(cur && !idleSet.has(cur) && cur!=='login') return;
            const pool=mainIdleGroups();
            if(!pool.length) return;                       /* ⚠️ 判空，真源这里会崩 */
            /* 去重：只排除上一条 */
            let avail=pool;
            if(lastChatEvent && pool.length>1){
              avail=pool.filter(x=>x!==lastChatEvent);
              if(!avail.length) avail=pool;
            }
            const h=avail[Math.floor(Math.random()*avail.length)];
            lastChatEvent=h;
            if(play(h)){
              try{
                const selEl=document.getElementById('l2actions');
                if(selEl) selEl.value=h;
                const pill=document.getElementById('l2Hit');
                if(pill) pill.textContent='放置 30s → '+h;
              }catch(e){}
              try{ window.__l2AutoPlayLog=(window.__l2AutoPlayLog||[]).concat([[h,Date.now()]]).slice(-20); }catch(e){}
            }
          }catch(e){}
        }, IDLE_AUTO_MS);
      }catch(e){}
    }
    try{ window.__l2ArmIdleAuto=armIdleAutoTimer;
         window.__l2IdleAutoState=()=>({armed:!!_idleAutoTimer, last:lastChatEvent, ms:IDLE_AUTO_MS}); }catch(e){}
'''


def main():
    raw = io.open(P, encoding='utf-8', newline='').read()

    # ── ① 替换 if(!g) 空白分支 ──
    lines = raw.split('\n')
    gstart = None
    for i, l in enumerate(lines):
        if 'if(!g){' in l and i > 10000:
            gstart = i
            break
    if gstart is None:
        print('✗ 找不到 if(!g){')
        return 1
    depth = 0
    gend = None
    for k in range(gstart, min(gstart + 120, len(lines))):
        depth += lines[k].count('{') - lines[k].count('}')
        if k > gstart and depth == 0:
            gend = k
            break
    if gend is None:
        print('✗ 找不到 if(!g) 结束')
        return 1
    print(f'替换空白分支: 第 {gstart+1} ~ {gend+1} 行（{gend-gstart+1} 行）')
    lines[gstart:gend + 1] = BLOCK.split('\n')
    raw = '\n'.join(lines)

    # ── ② 插入 30s 自动播模块（放在 mainIdleGroups 之后） ──
    anchor = '      const mainIdleGroups=()=>{'
    if anchor not in raw:
        print('✗ 找不到 mainIdleGroups 锚点')
        io.open(P, 'w', encoding='utf-8', newline='').write(raw)
        return 1
    idx = raw.index(anchor)
    # 找该函数结束（'      };'）
    endm = raw.index('\n      };', idx) + len('\n      };')
    raw = raw[:endm] + '\n' + BLOCK2 + raw[endm:]
    print('已插入 30s 自动播模块')

    io.open(P, 'w', encoding='utf-8', newline='').write(raw)
    print('✅ 完成')
    return 0


if __name__ == '__main__':
    sys.exit(main())

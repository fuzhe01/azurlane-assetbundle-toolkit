#!/usr/bin/env python3
"""补回 `mainIdleGroups()` 本体（§310 重建的一部分）+ 插入 30s 自动播模块。

## 背景
```
昨天删「空白播 main_N」时，把 `mainIdleGroups()`（候选池计算）一并删了
但按真源重建时它是必需的：
  真源 `GetShipMainEvents(skinId, intimacy)` → main_1..N，N 由 `GetMainSceneWordCnt` 定
  本页等价物就是这个函数（台词正文上限 cap）
```

## 真源算法（`shipwordhelper.lua:313-331` + `assistantinfo.lua:111-125`）
```lua
N = #split(pg.ship_skin_words[skin].main, "|")          -- main 字段按 | 切分的条数
  + count(main_extra where 门槛 <= intimacy)            -- 高亲密度变体累加
GetShipMainEvents → { main_1, main_2, ..., main_N }
filterAssistantEvents → 再按 tonumber(N) <= cnt 过滤一道
```
**⇒ 没有正文的档位不进池**（只有 main_1/2 有正文时 cnt=2，main_3 不播）。

## 本页等价
```
wordsOf(sk.key) 返回该皮肤的台词表；键含 `main_1` 与 `main1` 两种写法
cap = 有正文的最大编号
池 = 存在的 main_N 里 N <= cap 的那些（cap=0 时退回全部存在的，兼容无台词皮肤）
```
"""
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'

POOL = '''      /* ═══ 🔴 2026-11-06（§310）`mainIdleGroups()`：`main_1..N` 候选池 ═══
         ## 真源（`shipwordhelper.lua:313-331` + `assistantinfo.lua:111-125`）
         ```lua
         N = #split(pg.ship_skin_words[skin].main, "|")       -- main 字段按 | 切分的条数
           + count(main_extra where 门槛 <= intimacy)         -- 高亲密度变体累加
         GetShipMainEvents(skinId, intimacy) → { main_1, main_2, ..., main_N }
         filterAssistantEvents → 再按 tonumber(N) <= cnt 过滤一道
         ```
         **⇒ 没有正文的档位不进池**（只有 main_1/2 有正文时 cnt=2，main_3 不播）。

         ## 本页等价
         ```
         wordsOf(sk.key) 返回该皮肤的台词表（键含 `main_1` 与 `main1` 两种写法）
         cap = 有正文的最大编号
         池 = 存在的 main_N 里 N <= cap 的那些
             （cap=0 ⇒ 退回全部存在的，兼容没有台词数据的皮肤）
         ```
         ⚠️ 亲密度：**画廊没有亲密度概念** ⇒ 恒用 0 档（真源点击空白也用 0：
            `mainbasepainting.lua:459 GetIdleEvents` 里 `GetShipMainEvents(..., 0)`）。
         ⚠️ `main_3` 的「缺档回退」是**另一条路径**（`live2dpainting.lua:236-238`，
            与本池上限无关）⇒ 两者必须分开，见 `__l2MainFallback`。 */
      const mainIdleGroups=()=>{
        try{
          const out=[];
          for(const gg of groups){
            const m=/^main_(\\d+)$/.exec(String(gg));
            if(m) out.push([gg,parseInt(m[1],10)]);
          }
          if(!out.length) return [];
          const w=(typeof wordsOf==='function')? (wordsOf(sk.key)||{}) : {};
          const cap=out.reduce((mx,it)=>
            (((w[it[0]]||w['main'+it[1]]))? Math.max(mx,it[1]) : mx), 0);
          return out.filter(it=> !cap || it[1]<=cap).map(it=>it[0]);
        }catch(e){ return []; }
      };
'''

AUTO = '''    /* ═══════════════════════════════════════════════════════════════════════════════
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
           if OnEnableTimerEvent() then             -- Live2D 走基类 `return true`（:272-274）
               slot1 = CollectIdleEvents(lastChatEvent)
               lastChatEvent = slot1[math.ceil(math.random(#slot1))]
               PrepareTriggerAction(lastChatEvent); OnTriggerEventAuto(); RemoveTimer()
           end
       ```
       **语义 = 「每次交互后重排一次性 30 秒；到点随机播一条 main_N；
                播完不再自动续，要等下一次交互或播完事件重新武装」**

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
       ## 重排点（真源全集 `:241` `:346` `:506` `:567` `:55`）
       ```
       TriggerEvent（任何点击/触发） · OnDisplayWordEnd（一条台词播完）
       EnableOrDisableMove(false) · _Resume · Load 完成
       ⇒ 本页在：空白点击成功、play() 成功、动作播完回落、切皮肤时重排
       ```
       ⚠️ **判空**：真源空池会崩（`math.ceil(math.random(0))` 非法区间）⇒ 本页先判空再抽。
       ⚠️ **不复刻真源「取到 N+1=nil 静默不播」的越界 bug**（`math.Random(0,#pool)+1`）。 */
    let _idleAutoTimer=null;
    let lastChatEvent=null;
    const IDLE_AUTO_MS=30000;                 /* 真源 `:256` 的字面量 30（秒） */
    function armIdleAutoTimer(){
      try{
        if(_idleAutoTimer){ clearTimeout(_idleAutoTimer); _idleAutoTimer=null; }
        if(window.__l2Paused) return;         /* 真源 `:247 isPuase` */
        _idleAutoTimer=setTimeout(()=>{
          _idleAutoTimer=null;
          try{
            if(window.__l2Paused) return;
            const cur=String((mm.state&&mm.state.currentGroup)||'');
            /* 正在播非待机动作 ⇒ 不打断（与真源 force=nil 同一判据） */
            if(cur && !idleSet.has(cur) && cur!=='login') return;
            const pool=mainIdleGroups();
            if(!pool.length) return;                       /* ⚠️ 判空，真源这里会崩 */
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
    try{
      window.__l2ArmIdleAuto=armIdleAutoTimer;
      window.__l2IdleAutoState=()=>({armed:!!_idleAutoTimer, last:lastChatEvent, ms:IDLE_AUTO_MS});
    }catch(e){}
'''


def main():
    raw = io.open(P, encoding='utf-8', newline='').read()
    if 'const mainIdleGroups=()=>{' in raw:
        print('⊘ mainIdleGroups 已存在，跳过')
    else:
        anchor = '      if(!g){'
        if anchor not in raw:
            print('✗ 找不到 `if(!g){` 锚点')
            return 1
        raw = raw.replace(anchor, POOL + anchor, 1)
        print('✅ 已补回 mainIdleGroups()')

    if 'function armIdleAutoTimer' in raw:
        print('⊘ armIdleAutoTimer 已存在，跳过')
    else:
        anchor2 = '      };\n      if(!g){'
        # 插在 mainIdleGroups 结束之后（= if(!g){ 之前）
        raw = raw.replace(anchor2, '      };\n' + AUTO + '      if(!g){', 1)
        print('✅ 已插入 30s 自动播模块')

    io.open(P, 'w', encoding='utf-8', newline='').write(raw)
    print('完成')
    return 0


if __name__ == '__main__':
    sys.exit(main())

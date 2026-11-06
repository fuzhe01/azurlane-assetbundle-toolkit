#!/usr/bin/env python3
"""§325 给 30s 定时器加**分阶段诊断出口**，定位「armed 但从不播」的真因。

## 现状
```
verify_idle_auto_30s.py 实测：真等 34 秒后 __l2AutoPlayLog 仍 0 条
  ✅ armed === true（定时器武装了）
  ✅ ms === 30000
  ✅ 等待前 log 为空（阴性有区分力）
  ❌ 等 34 秒后 log 仍 0 ⇒ 要么没触发，要么触发了但中间某步 return
```

## 回调内的 5 个可能退出口（每个都静默 return）
```
① `if(window.__l2Paused) return;`
② `if(cur && !idleSet.has(cur) && cur!=='login') return;`
③ `if(!pool.length) return;`            ← 我怀疑这里（mainIdleGroups 可能返回空）
④ `if(play(h))` 为 false ⇒ 不记录
⑤ 整个 try 被 `catch(e){}` 吞掉 ⇒ 连异常都看不到
```

## 本改动（只加诊断，不改行为）
```
在回调开头 +1 计数 `__l2IdleAutoFired`
在每个退出口记原因 `__l2IdleAutoWhy`
catch 里记异常 `__l2IdleAutoErr`（原来全吞）
出口 `__l2IdleAutoDiag()` 一次读全部
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'
N = '\r\n'

OLD = N.join([
    "        _idleAutoTimer=setTimeout(()=>{",
    "          _idleAutoTimer=null;",
    "          try{",
    "            if(window.__l2Paused) return;",
    "            const cur=String((mm.state&&mm.state.currentGroup)||'');",
    "            /* 正在播非待机动作 ⇒ 不打断（与真源 force=nil 同一判据） */",
    "            if(cur && !idleSet.has(cur) && cur!=='login') return;",
    "            const pool=mainIdleGroups();",
    "            if(!pool.length) return;                       /* ⚠️ 判空，真源这里会崩 */",
])

NEW = N.join([
    "        _idleAutoTimer=setTimeout(()=>{",
    "          _idleAutoTimer=null;",
    "          /* 🔴 2026-11-06（§325）**分阶段诊断**：回调内每个静默 return 都记原因",
    "             ## 为什么需要",
    "             ```",
    "             实测：armed=true 但真等 34 秒 __l2AutoPlayLog 仍 0 条",
    "             回调里有 5 个静默退出口 + catch(e){} 全吞 ⇒ 完全看不到卡在哪",
    "             ⇒ 加计数 __l2IdleAutoFired / 原因 __l2IdleAutoWhy / 异常 __l2IdleAutoErr",
    "             ```",
    "             ## 判据（三选一）",
    "             ```",
    "             fired=0            ⇒ 定时器**根本没触发**（Chrome 后台节流 / 被 clearTimeout）",
    "             fired>0 & why=paused  ⇒ 被 __l2Paused 挡住",
    "             fired>0 & why=action  ⇒ 被「正在播非待机动作」挡住",
    "             fired>0 & why=emptypool ⇒ mainIdleGroups() 返回空（我怀疑的主因）",
    "             fired>0 & why=playfail ⇒ play() 返回 false",
    "             fired>0 & err≠null  ⇒ 回调抛异常被吞（TDZ / 未定义）",
    "             ``` */",
    "          try{ window.__l2IdleAutoFired=(window.__l2IdleAutoFired||0)+1; }catch(e){}",
    "          try{",
    "            if(window.__l2Paused){ window.__l2IdleAutoWhy='paused'; return; }",
    "            const cur=String((mm.state&&mm.state.currentGroup)||'');",
    "            /* 正在播非待机动作 ⇒ 不打断（与真源 force=nil 同一判据） */",
    "            if(cur && !idleSet.has(cur) && cur!=='login'){ window.__l2IdleAutoWhy='action:'+cur; return; }",
    "            const pool=mainIdleGroups();",
    "            if(!pool.length){ window.__l2IdleAutoWhy='emptypool'; return; }   /* ⚠️ 真源这里会崩 */",
])

OLD2 = N.join([
    "              try{ window.__l2AutoPlayLog=(window.__l2AutoPlayLog||[]).concat([[h,Date.now()]]).slice(-20); }catch(e){}",
    "            }",
    "          }catch(e){}",
    "        }, IDLE_AUTO_MS);",
])

NEW2 = N.join([
    "              try{ window.__l2AutoPlayLog=(window.__l2AutoPlayLog||[]).concat([[h,Date.now()]]).slice(-20); }catch(e){}",
    "              try{ window.__l2IdleAutoWhy='played:'+h; }catch(e){}",
    "            }else{ try{ window.__l2IdleAutoWhy='playfail:'+h; }catch(e){} }",
    "          }catch(e){ try{ window.__l2IdleAutoErr=String(e).slice(0,160); }catch(e2){} }",
    "        }, IDLE_AUTO_MS);",
])

# 出口
OLD3 = "      window.__l2IdleAutoState=()=>({armed:!!_idleAutoTimer, last:lastChatEvent, ms:IDLE_AUTO_MS});"
NEW3 = N.join([
    "      window.__l2IdleAutoState=()=>({armed:!!_idleAutoTimer, last:lastChatEvent, ms:IDLE_AUTO_MS});",
    "      /* §325 诊断出口：一次读全部（fired=0 就是定时器没触发） */",
    "      window.__l2IdleAutoDiag=()=>({",
    "        fired:window.__l2IdleAutoFired||0,",
    "        why:window.__l2IdleAutoWhy||null,",
    "        err:window.__l2IdleAutoErr||null,",
    "        armed:!!_idleAutoTimer,",
    "        pool:(()=>{ try{ return mainIdleGroups(); }catch(e){ return 'ERR:'+e; } })(),",
    "        cur:(()=>{ try{ return String((mm.state&&mm.state.currentGroup)||''); }catch(e){ return 'ERR:'+e; } })()",
    "      });",
])


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if '__l2IdleAutoDiag' in text:
        print('⊘ 已加')
        return 0
    for name, old in (('回调头', OLD), ('回调尾', OLD2), ('出口', OLD3)):
        if old not in text:
            print(f'✗ {name}: 锚点不存在')
            return 1
        if text.count(old) != 1:
            print(f'✗ {name}: 出现 {text.count(old)} 次')
            return 1
    text = text.replace(OLD, NEW, 1).replace(OLD2, NEW2, 1).replace(OLD3, NEW3, 1)
    if md5(P) != before:
        print('✗ 写前变了')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(text)
    print(f'✅ 已加诊断  md5 {before} → {md5(P)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
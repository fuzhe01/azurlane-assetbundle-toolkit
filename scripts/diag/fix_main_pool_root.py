#!/usr/bin/env python3
"""§326 修 §310 的真根因：`mainIdleGroups` 读错了变量 + `mm` 闭包不可达。

## 实测根因（§325c 极简探针）
```
① motionManager.definitions 有 55 个 key，其中 **3 个 main_***：["main_1","main_2","main_3"]
② motionManager.groups 只有 **1 个 key：["idle"]**
   ⇒ `groups` 是「当前正在播放的组集合」，不是「全部动作组」
③ mainIdleGroups() 读的是 `groups` ⇒ **永远返回空** ⇒ 30s 自动播从未工作过

④ 另外 `__l2IdleAutoDiag().cur` 报 `ReferenceError: mm is not defined`
   ⇒ 该出口/回调里的 `mm` 闭包引用不可达（同 §290 的 TDZ 类）
```

## 修法（两处，都用「现取」而非闭包变量）
```
① mainIdleGroups：`for(const gg of groups)` → 现取 definitions 的 keys
② armIdleAutoTimer 回调 + __l2IdleAutoDiag：`mm` → `mdl.internalModel.motionManager`（同作用域的确定引用）
   ⚠️ 若 `mdl` 也不可达 ⇒ 退回 `window.__l2ModelRef()`
```

## 判据（修完必须变绿）
```
某模型（如 ougen_8，definitions 有 main_1/2/3）：
  `__l2IdleAutoDiag().pool` 必须 = ["main_1","main_2","main_3"]（受台词条数 cap 过滤）
  `__l2IdleAutoDiag().cur`   必须是真实组名（不是 ERR）
  真等 34 秒 ⇒ `__l2AutoPlayLog` ≥ 1 条
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'
N = '\r\n'

# ① mainIdleGroups：groups → 现取 definitions
A_OLD = N.join([
    "          const out=[];",
    "          for(const gg of groups){",
    "            const m=/^main_(\\d+)$/.exec(String(gg));",
])
A_NEW = N.join([
    "          const out=[];",
    "          /* 🔴 2026-11-06（§326）**读 definitions，不读 `groups`**",
    "             ## 实测根因（§325c）",
    "             ```",
    "             ougen_8: motionManager.definitions 有 55 个 key，其中 3 个 main_*: [main_1,main_2,main_3]",
    "                      motionManager.groups 只有 **1 个 key: [idle]**",
    "             ⇒ `groups` 是「**当前正在播放的组集合**」，不是「全部动作组」",
    "             ⇒ 原实现读 groups ⇒ **永远返回空** ⇒ 30s 自动播从未工作过",
    "             ```",
    "             ## 为什么之前没发现",
    "             ```",
    "             `verify_idle_auto.py` 验证「有 main_* 组」时读的是 `motionManager.definitions`（对的），",
    "             而 `mainIdleGroups()` 读的是 `groups`（错的）⇒ **验证与实现读的不是同一个东西**",
    "             ```",
    "             ⚠️ 必须带 try：definitions 在模型未就绪时可能是空 ⇒ 返回 [] 而不是抛错。 */",
    "          let _allGroups=[];",
    "          try{",
    "            const _m=(window.__l2ModelRef?window.__l2ModelRef():null)||mdl;",
    "            const _defs=(_m&&_m.internalModel&&_m.internalModel.motionManager",
    "                         &&_m.internalModel.motionManager.definitions)||{};",
    "            _allGroups=Object.keys(_defs);",
    "          }catch(e){ _allGroups=[]; }",
    "          for(const gg of _allGroups){",
    "            const m=/^main_(\\d+)$/.exec(String(gg));",
])

# ② armIdleAutoTimer 回调里的 mm → 现取
B_OLD = "            const cur=String((mm.state&&mm.state.currentGroup)||'');"
B_NEW = ("            /* §326：`mm` 闭包引用实测不可达（§325c 报 ReferenceError）⇒ 现取 */\r\n"
         "            let _cmm=null; try{ _cmm=(window.__l2ModelRef?window.__l2ModelRef():null)||mdl; }catch(e){}\r\n"
         "            const _mm2=_cmm&&_cmm.internalModel&&_cmm.internalModel.motionManager;\r\n"
         "            const cur=String((_mm2&&_mm2.state&&_mm2.state.currentGroup)||'');")

# ③ 诊断出口里的 mm → 现取
C_OLD = "        cur:(()=>{ try{ return String((mm.state&&mm.state.currentGroup)||''); }catch(e){ return 'ERR:'+e; } })()"
C_NEW = ("        cur:(()=>{ try{ const _m=(window.__l2ModelRef?window.__l2ModelRef():null)||mdl;\r\n"
         "                                 const _mm=_m&&_m.internalModel&&_m.internalModel.motionManager;\r\n"
         "                                 return String((_mm&&_mm.state&&_mm.state.currentGroup)||'');\r\n"
         "                               }catch(e){ return 'ERR:'+e; } })()")


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if '_allGroups' in text and '_mm2' in text:
        print('⊘ 已修')
        return 0
    for name, old in (('① mainIdleGroups', A_OLD), ('② 回调 mm', B_OLD), ('③ 诊断出口 mm', C_OLD)):
        if old not in text:
            print(f'✗ {name}: 锚点不存在')
            return 1
        n = text.count(old)
        if n != 1:
            print(f'✗ {name}: 出现 {n} 次')
            return 1
    text = text.replace(A_OLD, A_NEW, 1).replace(B_OLD, B_NEW, 1).replace(C_OLD, C_NEW, 1)
    if md5(P) != before:
        print('✗ 写前变了')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(text)
    print(f'✅ 已修  md5 {before} → {md5(P)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
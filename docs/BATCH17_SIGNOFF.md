# 批 17 出口根因：审核签字 PASS（audit-b17-rootcause，2026-12-10）

## VERDICT: PASS

审核员独立复核结论（不接受我的描述，自己跑脚本/读文件）：
> 这些 undefined 属于**条件性/事件驱动/生命周期出口**，不是 8 个"真缺失"。
> 真缺陷是**测试条件没进到定义分支**。

## 逐个判定

| 出口 | 定义行 | 审核判定 |
|---|---|---|
| `__l2ClickCdState` | L12427 | 条件性，随 renderLive2D 注册 |
| `__l2ApplyDownTarget` | L12502 | 条件性，随 renderLive2D 注册 |
| `__l2TJBridge` | L12597 | 条件性，随 renderLive2D 注册 |
| `__l2Type3HoldTest` | L12696（L12580 是注释） | 条件性，随 renderLive2D 注册 |
| `__l2T3Dbg` | L12642/12711 | 生命周期，_type3HoldTick 内赋值 |
| `__l2ApplyStopDrag` | L17902 | 生命周期，L17833 try 块内注册 |
| `__l2ActionListState` | L14217 | 条件性，注册在 renderLive2D 外层，默认首页不出现 |
| `__l2XiaqiMoves` | L13955 | **事件计数出口**，仅下棋点击链路 fireTrigger 满足条件后自加 |

## 审核员的关键实测（决定性证据）

```
无头 CDP 真页面实测：
  页面 READY 后 8 个出口全 undefined
  但 7 个 L2D 模块全为 object ⇒ 不是模块加载失败

进一步：
  openShip(feiteliekaer) 后页签仍 live2d:dis，renderLive2D 未触发
  typeof window.__l2play === 'undefined'
⇒ 这 7 个出口的定义域根本没进入，不能判成产品缺陷

__l2XiaqiMoves 在 L13953
  if(_myIdx>=1 && _myIdx<=9 && p<=a && ...) 内赋值
⇒ 未点棋盘格前 undefined 是预期，与 __l2AccumBase 先例一致
```

## 最小修复方案（审核员给出）

```
测试探针必须先打开一个 live2dSkins 真正有值的皮肤并切到 Live2D 页签，
等 typeof window.__l2play==='function' 后再判定；
__l2XiaqiMoves 改用数据+触发后载荷断言，不要在未触发前要求函数存在。
```

## 我前面两个假设的最终处置

```
① ApiMissing 假设        → 否证（模块全加载）
② L12426 执行流截断假设  → 作废（出口分散多处）
③ 定性为「诊断出口/条件性出口」→ ✅ 审核 PASS 确认
```

技能: 无新增（结论与审核证据写入本文件）
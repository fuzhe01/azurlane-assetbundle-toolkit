# type=13/15 真点击判据 + 两个 D20 同族缺陷（2026-12-11）

> 用户要求把 type=13/15 推进到"真点击"级别；audit-reachability 的 REJECT 同时暴露了两个新缺口。

## 一、审核 REJECT 的三大问题（我的普查工具是无效的）

### ① 判据是同义反复

```js
canEnterClick = !!r.draw                              // :61-64
hasDraw       = samples.some(x=>x.draw) || s.click>0
anyOk         = reachable>0 || s.click>0
if (!anyOk && !hasDraw) → 被动规则
else if (!anyOk)        → 不可达      ← 与 click>0 互斥，永不可达
```

`click` 与 `hasDraw` 是同一条件 ⇒ `unreachable` **结构上恒空，与数据无关**。
阴性对照实测：把 D20 缺陷改回去，脚本仍判 ✅OK ⇒ **零区分力**。

### ② 入口清单漏 5 个通道

漏：`_listenerApplyFor(2)` / `splitDown` / `cosDown` / `_partStepRows` / `stateDown`。
且 `canEnterRel` 条件写错（真实是 `relation && relation.xy`），高估 2000+ 行。

### ③ 实测真不可达 32 行

| 类别 | 行数 | 性质 |
|---|---|---|
| draw 名不在 moc3（localHit 永不命中） | 23 | 真缺口（本轮未修） |
| type=15 的 8 格 | 8 | **D20 同族，本轮已修** |
| type=13 `beilaosenlin_2/TouchDrag11` | 1 | D20 同族（无 num，真源亦无） |

## 二、本轮修的两个真缺陷

### 缺陷 A：type=15 下棋 9 格全部不可达（D20 同族）

```
suweiaitongmeng_3 的 TouchDrag14~22：
  kind='typed'、action=None ⇒ ACTION_MAP 建表条件
  （kind==='action' && action/action_list/relation.map）一行都不满足
  ⇒ am=null ⇒ __l2FireTrigger 的 if(!am) return ⇒ fireTrigger 永不执行
  ⇒ 页面 :14037 的 if(t===15) 分支永远走不到
```

**修法（两处，因为 am 可能非空）**：

```
① if(!am) 分支里：查行表有没有 type=15 行，有就构造最小 am 交给 fireTrigger
② am.type===16 时也要转：TouchDrag14 同 draw 有 type=15（格）与 type=16（结果）两行，
   actionFor 优先返回 type=16（action='touch_idle6'）⇒ am 非空 ⇒ 走不到 ①
   ⇒ 需要额外的 t16→t15 重定向
```

**实测**：`fireRet={"t15":true,"fromT16":true,"ok":true,"draw":"TouchDrag14"}`
`last={"cell":"TouchDrag14","idx":1,"placed":true,"moves":1}` ⇒ **下棋真的落子了**。

### 缺陷 B：`dt8Down` 松手不清理（我上一轮引入的新缺陷）

```
原缺陷：type=8 一次都不执行
修完变：按一次之后**永不停止**（dt8Down 只在 __l2ApplyStopDrag 与自检出口清）
实测：注入按下后松手，再推 30 帧 ⇒ dlN 仍增长 30/30
真源 :256 stopDrag() 把 _active 置 false ⇒ 充能立即停
```

**修法**：`onUp` 的**所有提前 return 之前**（与 `relRelease`/`__l2ArmIdleAuto` 同位置）
加 `dt8Down=null;`，`onCancel` 同样加。

**消融实证**：
```
修复态 → p34 f0
消融（删 onUp 那行）→ p33 f1 <d20松手后充能必须>   ← 红的正是这条
恢复 → p34 f0
```

### 新增判据 d20④

```js
// 真实松手：派发 pointerup，让产品的 onUp 跑（不是调自检出口）
canvas.dispatchEvent(new PointerEvent('pointerup',...));
window.dispatchEvent(new PointerEvent('pointerup',...));
__l2Dt8Step(30);   // 再推 30 帧
ok(d20④, n2 === n1);   // dlN 不得再增长
```

⚠️ **踩过的坑**：第一版用 `__l2Dt8Clear()` 当"松手"，那是自检出口，
删掉 onUp 清理照样绿（消融 p34 f0）——**自证**。改成派发真实事件才有区分力。

## 三、判据总数与实测

断言总数 33 → 34（新增 d20④）。

```
wuzang_3          （type=8 唯一）→ p34 f0
suweiaitongmeng_3 （type=15 下棋）→ p34 f0
qiye_10           （type=13）    → p34 f0
guanghui_7        （D30 回归）   → p34 f0
```

⚠️ 加载慢的模型需要等 50s（38s 时 `__l2G5cDbg` 可能还没挂，会假失败）。

## 四、d24③ 降级为"可观测状态"（诚实标注）

`qiye_10/TouchDrag4` 的 `ignore_action=1`，真源 `:236 startDrag` 首句
`if ignoreAction and l2dIsPlaying then return` ⇒ 当前不在待机组时 fireTrigger **被合法拦下**。
实测该模型自检期间 `currentGroup='login'` ⇒ 恒被拦 ⇒ 判定链走不到 `t===13`。

```
本条现在验的是「判定链状态可区分」：
  · __l2T13Last 被新写 ⇒ 判定链走通（A）
  · 未写但 fireTrigger 确实返回了 am（被拦）⇒ B
两种都通过，但 **B 不构成"判定逻辑正确"的证据**。
真行为证据仍缺：需要一条能把模型稳定置于待机组的驱动
（`__l2play('idle')` 对 currentGroup='login' 无效）—— 待补。
```

## 五、遗留（明确记录，未修）

```
① 23 行 draw 名不在 moc3（localHit 永不命中）—— 审核发现，本轮未处理
   清单：buleisite_2/TouchIdle1..14(14) buao_3/TouchDrag2 gezi_2/TouchDrag9-11
        guanghui_7/TouchDrag8 mingji_2/TouchDrag5 nabulesi_2/TouchDrag10
        salimiye_2/TouchDrag1 tianlangxing_5/TouchDrag20
② 可达性普查脚本仍是无效判据（本轮只修了产品缺陷，没重写脚本）
③ d24③ 需要"切到待机组"的驱动才能升级为真行为判据
④ type=13 `beilaosenlin_2/TouchDrag11` 无 num（真源亦无）⇒ 永远不判定，属数据如此
```

技能: 无新增（"自检出口不能当被测路径"这条与既有 DoD 6.5 同源，已在该节覆盖）

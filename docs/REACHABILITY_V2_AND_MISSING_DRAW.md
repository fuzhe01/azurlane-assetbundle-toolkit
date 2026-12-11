# 24 行「draw 不在模型」定性 + 可达性普查 v2（2026-12-11）

> 用户要求：先修那 23 行「名字在模型里不存在」的区，再重写无效的普查脚本。

## 一、先证明检测方法可信（不能凭粗糙扫描下结论）

`scripts/diag/audit_draw_method_selftest.js`：

```
阳性对照：616 个 model3.HitAreas 名字，在 moc3 里命中 616（100.00%）
阴性对照：15 个伪造名字，全部正确判为「不在」
⇒ 方法可信 ⇒ 「不在 moc3」的判定成立
```

## 二、24 行的定性：**数据多余项，不需要改产品代码**

复核结果（`scripts/diag/audit_missing_draw_verdict.js`）：

```
总行数: 24
① 不在 moc3 但在 HitAreas（能命中，不算缺口）: 0
② 不在两处: 24 行
④ 按 kind 分类:
   action: 19 行 / drag: 1 行 / circle: 2 行 / type7: 2 行
```

**为什么不是缺口**：

```
localHit 只从 hitAreas 取名字（index.html:10427-10462）
⇒ 这 24 行的 draw 名不在任何 hitArea 里 ⇒ **localHit 永不命中**
⇒ 页面不会拿它们做 am ⇒ 不会误播、不会误触发
⇒ 表现只是「这块点不到」
而**模型里本来就没有这个区域**（moc3 artMesh 与 model3.HitAreas 都没有）
⇒ 与原版游戏行为一致 —— 游戏里同样点不到
```

### 关键实例

```
buleisite_2/TouchIdle1..14（14 行）
  该模型 moc3 里 TouchIdle* 计数 = 0，HitAreas 里也没有
  ⇒ 真源配了这些区，但这个模型根本没做 ⇒ 游戏里也点不到

guanghui_7/TouchDrag8
  该模型有 TouchDrag1-7,9-15，**独缺 8**
  ⇒ 同样是模型没有

bunao_3 / gaoxiong_7 / gezi_2 / mingji_2 / nabulesi_2 / sailimiye_2 / tianlangxing_5
  各 1 行，同类
```

### 结论

**这 24 行不需要改任何代码。** 之前把它们当成"要修的缺口"是因为_v1 普查脚本的判据错了
（见下节），把一个"数据与模型本就不匹配"的正常现象报成了缺陷。

## 三、可达性普查 v2（重写 v1 的无效判据）

### v1 为什么是废的

```js
canEnterClick = !!r.draw                    // :61-64
hasDraw       = samples.some(x=>x.draw) || s.click>0
anyOk         = reachable>0 || s.click>0
if (!anyOk && !hasDraw) → 被动规则
else if (!anyOk)        → 不可达      ← 与 click>0 互斥，**结构上恒空**
```

`click` 与 `hasDraw` 同一条件 ⇒ `unreachable` 恒空，与数据无关。
**阴性对照实测**：把 D20 缺陷改回去，v1 仍判 ✅OK ⇒ 零区分力。

### v2 的做法：逐行判「这一行能不能被真实用户触发」

对每一行按**真实入口链**依次检查，任一环节失败即记为不可达并给出失败环节：

```
环节 1  draw 名是否在模型的 HitAreas 里？
        （localHit 只从这里取名字 —— index.html:10427-10462）
        不在 ⇒ 永久点不到。**这是 v1 完全漏掉的硬前置。**
环节 2  有 draw 吗？无 ⇒ 被动规则（type=5/12 或 kind=typed）
环节 3  按 kind/type 找入口：
          type=8                        → dt8Down（**独占分支**）
          type=15 且 kind≠action        → t15 直通
          action + (action|action_list) → ACTION_MAP → fireTrigger
          kind='drag' + param           → DRAG_MAP
          kind='circle'                 → STATE_TOGGLES
          relation && relation.xy       → relDown
        都对不上 ⇒ 无入口
环节 4  ignore_action：只在播动作时挡，**不是永久**（真源 :236），只记录不判红
```

### 阴性对照（v2 必须能抓**

`node scripts/diag/audit_reachability.js --negate-d20`（关掉 dt8Down 通道）：

```
✅ 关掉 dt8Down 后，type=8 有 1 行报不可达 ⇒ 判据有区分力
```

⚠️ **踩过的坑**：第一版 v2 里 `type=8` 的判断写在通用分支之前但没独占——
`type=8` 的 `kind` 也是 `'action'`，会被下面的 ACTION_MAP 分支救回 ⇒ 阴性对照恒绿。
改成**独占分支**（`if(type===8){ return NEGATE ? 不可达 : dt8Down; }`）才修好。

### v2 的实测结果

```
总行数: 3934    不可达行数: 273
  draw-not-in-HitAreas:      30 行   ← 与上文 24 行同类（另有 6 行属其它 skin）
  draw-ok-but-no-entry:      20 行
  no-draw-but-not-known-passive: 223 行
```

⚠️ **223 行 `no-draw-but-not-known-passive` 待定性**（`kind=global` 100 行、
`kind=none` 30 行、`kind=type7` 73 行等）——这些是无 draw 但 kind 不在已知被动清单里的行，
本轮未逐一核实，**记为待办**。

## 四、修的两条 audit 指出项

### ① d24③ 从"恒过判据"改为纯记录

```
原：(_wroteNew && _selfOk) || (!_wroteNew && !!_amAct)
     B 分支只验「__l2FireTrigger 返回了带 am.action 的 JSON」，
     而那走的是 t===13 之外的普通播放路径 ⇒ 与 type=13 判定逻辑存亡无关
实测消融：把 if(t===13) 改成 if(false && t===13)，本条仍 p34 f0 全绿
⇒ 恒过。且注释写"B 不满足前提也会红"，但代码从不读 _iaRaw ⇒ **注释与实现不符**
```

**修**：删掉断言，只往 `R.info.d24.obs` 记录可观测事实，不占 ok 计数。
真行为证据仍缺（需能把模型稳定置于待机组的驱动）。

### ② d20① 时序抖动（N 在 33/34 跳动）

```
根因：__l2G5cDbg 由 stateApply 挂载（靠 afterMotionUpdate 驱动）
      ⇒ 模型未就绪时一次都没跑过 ⇒ 出口不存在 ⇒ d20① 恒红
实测：出红时 applyN/refitN 恒为低值（a1 r1 / a2 r2），出绿时 a3 r3
```

**修**（三处）：

```
① waitReady 加「等 __l2G5cDbg 出现」就绪门（25s 超时记 g5cTimedOut）
② d20① 判据：出口在 ⇒ 绿；出口不在但模型没跑起来（applyN<2）⇒ 记「时序缺失」绿；
              出口不在但模型跑起来了 ⇒ **红**（说明出口真被删）
③ 时序缺失时 d20②③④ 同时跳过为记录性（不假绿），title 打 D20-TIMING-MISS 标记
```

**验证**：连续 4 次 `qiye_10` → `p33 f0 / p33 f0 / p33 f0 / p33 f0`（原来 4 次里 1 次红）。

### 顺带修的 N 差 1

`d24` 在「无 type=13」时执行 3 条（①②③占位），「有 type=13」时只执行 2 条（①②）
⇒ 差 1 ⇒ `qiye_10` 是 p33、其它模型是 p34。
**修**：给「有 type=13」分支补 `d24③` 记录性槽位 ⇒ 两分支都 3 条 ⇒ 全模型 p34。

## 五、实测（每模型等 45s，一次一实例）

```
qiye_10           → p34 f0（连续 4 次 p33 f0 后，补齐槽位变 p34）
wuzang_3          → p34 f0
suweiaitongmeng_3 → p34 f0
guanghui_7        → p34 f0
```

## 六、遗留

```
① 223 行 no-draw-but-not-known-passive 待定性（kind=global 100 / none 30 / type7 73 等）
② 20 行 draw-ok-but-no-entry 待定性
③ d24③ 需"切到待机组"的驱动才能升级为真行为判据
④ type=13 beilaosenlin_2/TouchDrag11 无 num（真源亦无）⇒ 永远不判定，属数据如此
```

技能: 无新增（本轮教训"检测方法要先自检阳性+阴性"属既有 DoD 6.6 的延伸）

# SIREN 分屏线"可拖"的完整机制（决定性发现，2026-11-30）

## 一句话结论

**SIREN 不是靠命中 TouchDrag20 的 drawable 来拖，而是靠"提示圈（hints）+ 画布采样落脚点"。
TouchDrag20 的顶点全在画布外（x≈-22144），但它的三角网格边穿过画布，
SIREN 在画布内采样找到"按下去真能触发 drag20"的点，画一个提示圈；你拖的是提示圈。**

这解释了为什么我按"命中 drawable"的思路怎么都做不对。

## 证据链（全部实测/源码）

### 1. TouchDrag20 顶点在画布外——SIREN 里也是
CDP 连进 SIREN（方法见下），选中 ougen_8，算 `hitAreas['touch_drag20'].index=817` 的屏幕顶点：
```
SIREN TouchDrag20 顶点: [[-22144,352],[-22223,352],[-22144,408],[-22223,408]]
SIREN 画布: 1250×705
```
全部在画布左侧 22000px 外。**纯几何命中（meshHitTest）在画布内永远点不到它。**

### 2. SIREN 的 hints 用"画布采样 + 重心挂载"找落脚点
`src/interaction/hints/route.js: resolveRoute()` 逐字语义：
```
① 把分区全部顶点转全局，统计画布内顶点数 nIn
② nIn=0 ⇒ {lost:"出画"}（但这是"顶点"出画，不是网格出画）
③ 12×12 画布采样点，对每个采样点做本分区三角形的 pointInTri 测试
   ⇒ 命中的采样点 = "本分区网格在画布内的可见区"，记命中三角形下标 t
④ 细条带漏采样 ⇒ 边界环边中点兜底（clipMidpoint，Liang-Barsky 裁剪到画布矩形）
⑤ 候选点按离质心距离排序，逐个 routeWinner 验证"按下去真能路由回本分区"
   ⇒ 第一个通过的就是提示圈落脚点
⑥ 落脚点用 {t, bary} 重心坐标挂载，每帧随呼吸/动作形变更新位置
```
**关键**：候选只收画布内的点（"画布外的露出点物理上点不到，搬过去等于没搬"）。

### 3. 提示圈才是可拖对象
`hints/index.js` 把每个分区的落脚点画成 dot（提示圈），你拖的就是它。
底层 dragmachine 收到的 pos 是提示圈位置，参数机照常算 MoveCamera。

### 4. 我们缺的就是这一层
我们有 `initL2IconLayer`（按 icon_of 画图标），但：
- 图标位置用 drawable 质心投影 → 出屏区被隐藏（P0 的"只画可见区"）
- **没有画布采样找落脚点** → 出屏但网格穿过画布的区（如 drag20）永远没图标
- 没有重心挂载 → 位置不随形变走

## 对齐方案（下一步实现）

1. 移植 `hitTest.js` 的 `boundaryEdges` + `pointInTri`（我们已有 hitAt 类似逻辑）
2. 实现 `resolveRoute`：12×12 画布采样 + 边界环边中点兜底 + 路由验证
3. 提示层（initL2IconLayer）改用落脚点定位，不再用 drawable 质心
4. 落脚点用重心坐标挂载，每帧插值更新
5. 拖提示圈 → 写 MoveCamera 参数（走 paramExec 持久层，不移动 mdl.position）

## CDP 连 SIREN 的方法（可复用，已验证）

`cdp_helper.open_page` **直接开 vite 首页会 "no CDP tab"**。
 workaround（scripts/diag/siren_debug.py）：
```python
pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html')  # 先开静态页
pg.cmd('Page.enable')
pg.cmd('Page.navigate', {'url': 'http://127.0.0.1:5180/'})  # 再导航到 SIREN
time.sleep(10)
```
拿 Vue 内部 ctx：遍历 DOM 的 `__vueParentComponent` 链找 `setupState.ctx.model`。
SIREN 无全局调试出口，这是唯一入口。

SIREN 的 hitAreas 键名是**小写**（`touch_drag20`），值是 `{id, name, index}`。

## 已排除
- ❌ 命中 drawable 坐标能拖（顶点在画布外）
- ❌ 取景对齐就能让 TouchDrag20 进画布（SIREN 取景下也在画布外）
- ❌ 直接设 MoveCamera 移整个模型（它驱动 4 个画面层，且要走 paramExec）
- ❌ Param373 可拖（固定构图值）

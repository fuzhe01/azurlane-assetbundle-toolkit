# 剩余 11 行不可达：定性、修复与两轮审核返工（2026-12-11 → 2026-12-12）

状态：✅ 实现已修 + 判据已重建（等最终审核签字）
关联提交：`67de378`（初版）→ 本文档描述的返工

## 0. 一句话

11 行里只有 **5 行**通道缺失（已补），其余 6 行是**普查判据口径**问题。
但这 5 行在当前模型上**实际不可点**，所以补通道**不产生可见行为差异** —— 这一点是
2026-12-12 浏览器实测后才发现的，初版文档把它写成「用户可见的缺陷」是**错的**。

## 1. 11 行的最终定性

| 皮肤 | draw | 真源结论 | 页面状态 |
|---|---|---|---|
| `pizibao_2` | TouchDrag10/11/13/14 | **通道缺失**（`type=2` + `at.target` + 无 action） | 修前无入口 → 已补 |
| `beilaosenlin_2` | TouchDrag9 | 同上 | 同上 |
| `guandao_2` | TouchDrag1 | **真源惰性**（`type=nil`、无 offset ⇒ 三段全早退） | 无入口 = 与真源一致 |
| `xiafei_4` | TouchDrag9 | 同上 | 同上 |
| `beilaosenlin_2` | TouchDrag11 | `type=13` 从动行（跟随 `at.parameter`） | 同 draw 的 `kind=drag` 行已进 DRAG_MAP |
| `yuekechengii_3` | TouchDrag6/7 | `type=7` listener | `state_sets` 已由 `_truthStateFor` 聚合 |
| `ougen_8` | （空 draw） | `type=7`，只有 `listener_data`、无 `state_sets` | 页面 `_zoneStateFor` 直读 `listener_data.change` |

普查：35 → **24**（全部 `draw-not-in-moc3-at-all`，已定性为数据多余项）；
`--negate-d20` 仍能抓出 type=8 ⇒ 判据仍有区分力。

## 2. 真源依据（`live2ddrag.lua`，逐字）

```lua
:1022 elseif slot1 == Live2DPainting.DRAG_CLICK_ACTION then   -- type=2
:1023     if slot0:checkClickAction() then
:1401 checkClickAction:
:1413     slot1 = math.abs(up.x-down.x) < 30 and math.abs(up.y-down.y) < 30
:1414     slot2 = upTime - downTime < 0.5
:1416     if not actionTrigger.down and slot1 and slot2 then ...
:470  elseif not actionTrigger.action then      -- 没有 action 的行
:474      slot7 = actionTrigger.target or nil
:499      if slot7 then
:500          slot0:setTargetValue(slot7)        -- ★ 写目标
:483      slot0:setTriggerActionFlag(false)      -- ★ 当场解互斥锁
:1327 nextTriggerTime = limitTime                -- 冷却 = limit_time
:2     var slot1 = 4                              -- limitTime 缺省 = 4 秒
:58    limitTime = limit_time > 0 and limit_time or uv1
```

**关键**：`down` 只决定**何时**触发（`:1403` 按下 / `:1413` 松开），**不决定写不写**。

## 3. 实现（三处）

### 3.1 `_applyDownTarget` 接受「无 down 的点击行」
```js
const _applyDownTarget=(row,fromClick)=>{ ... if(!at0.down && !fromClick) return false; ...
```

### 3.2 回弹只在 `revert>0` 时登记
真源 `setParameterRevert(:283)` 只在 `revert>0` 设 `parameterToStart`，
`checkReset(:928)` 没有它则永不回弹 ⇒ `revert<=0` 不回弹。
**零影响证明**：`down + at.target` 且无 action 的行里 `revert<=0` 的 **0 行**
（`scripts/diag/verify_11_rows_valuechain.js` C 段）。

### 3.3 onUp 新增「点击写目标」分支
抽出 `_clickTargetRows(drawName)`（行筛选）与 `_clickTargetApply(row)`（执行），
onUp 调用它们，并注册两个出口 `__l2ClickTargetRows` / `__l2ClickTargetApply`。
冷却 `_coolMark(row.draw, limit)` 后**立刻** `_coolRelease`（对齐 `:1327` / `:483`）。
缺省 `limit_time` 用 **4**（真源 `:2` + `:58`），不是 0.2。

过滤器**排除拖动行**（`r.kind!=='drag' && r.dragable!==true`）：
该过滤在数据上匹配 10 行，其中 5 行 `kind=drag`（`bailong_3` ×3、`feiteliedadi_3` ×2）。
它们今天被拖拽分支早退挡住（零行为变化），但补一条 `type=13` 兄弟行就会放行
⇒ 粘滞写入（`revert=-1` 永久不回弹）⇒ 必须先排掉。

## 4. 两轮审核的返工记录（**这一节是本轮最有价值的部分**）

### 4.1 audit-regress-3c（NEEDS_FIX，四条）

| # | 问题 | 修法 |
|---|---|---|
| F1 | `d36②` 直调导出函数，**绕开 onUp** ⇒ 把 onUp 的 `true` 去掉它仍绿 | 改为验证**通道三环**（筛选/执行/接线），接线交给静态脚本 |
| F2 | `soN=-1` 同时表示「函数不存在」与「返回 null」 | 改三态：`-2` 缺失 / `-1` 返回 null / `-3` 抛异常 |
| F3 | 过滤器放进 5 行 `kind=drag`，与注释矛盾 | 显式排除 `kind==='drag'` / `dragable===true` |
| F4 | `d36①` 恒真却计入 `assertTotal` ⇒ 强度虚高 | 标为记录项；`assertTotal` 按**实际 push 条数**写 |

### 4.2 audit-click-target（NEEDS_FIX，六条）

| # | 问题 | 修法 |
|---|---|---|
| F1 | **`rowsN=-1` 时 fail-open**：`__l2Rows` 未挂上 ⇒ 走「无此形态 ⇒ ok(true)」 | 行数据未就绪 ⇒ 三条全**判红** + `D36-ROWS-NA` |
| F2 | 基线不可复现（`p29 f6`） | 根因是 `waitReady` 25s 超时；已把超时与 NA 都显式化 |
| F3 | `verify_11_rows_valuechain.js` 自证红（EXIT=1，3 个 unknown） | 补 2 条分支；`unknown(:707)` 单列不计入 unknown ⇒ EXIT=0 |
| F4 | `limit_time` 缺省写成 0.2，真源是 **4** | 改为 4 |
| F5 | 部署闸红（35/37） | 按 DoD 顺序 deploy→commit→relink→check |
| F6 | `assertTotal` 与注释矛盾 | 与实测条数对齐 |

## 5. 两个必须记录的真源解读修正

### 5.1 `:707` 是死代码还是丢寄存器 —— **仍未定**（`unknown(:707)`）
文本层面 `:693 slot1 = nil`、`:706 if slot1 then` 恒假 ⇒ `:707` 是死代码。
但 `CN/view/ship/` 全目录 grep `offsetDrag` 只有本文件，而 `offsetDragX/Y` 的消费者
只有 relation(`:849/:852`)、存档(`:1496`)、type=5 判定(`:1079/:1083`) ——
**没有一处把拖动偏移写进 `parameterTargetValue`**，`:707` 是唯一一条。
数据侧：`offset` 非零 **401** 行，带 `relation.map` 的只有 **1** 行。

⇒ 若真死，400 行拖动行拖起来参数纹丝不动，而配置里 `offset_x`/`drag_direct`/`range` 俱全 ⇒ 讲不通。
⇒ **记为 `unknown(:707)`**，等活体探针定性；**不写进任何 anchor 当依据**。

**2026-12-12 独立审核（chk-707c）**：倾向**丢寄存器**，理由：
`:693 slot1=nil` 后 `:695-705` 无再赋值、`:706` 恒假、`:707` 执行 0；
全目录 grep `offsetDrag` 仅命中本文件 1 处；
`offsetDragX/Y` 的全部用途（`:103/:104/:262-267/:351-356/:699/:703/:849/:852/:944-951/
:1079/:1083/:1359-1369/:1489-1490/:1496-1497/:1509-1510`）中**写进
`parameterTargetValue` 的是 0 处**；`offset` 非零 401 行、带 `relation.map` 仅 1 行。
⇒ 若 `:707` 真死，拖动只改 `offsetDragX/Y`/relation/触发阈值，主
`parameterTargetValue` 全程 0 写入 ⇒ 与 401 条非零拖动配置冲突。
⚠️ 审核明确说**还差铁证**：原 Lua / 字节码 `:698-704` 是否给 `slot1` 赋值，
或运行时拖一次前后对比 `parameterTargetValue` ⇒ **维持 `unknown(:707)`**，不改代码。

### ✅ 2026-12-12 活体拖动探针：**定案为「丢寄存器」**（`unknown(:707)` 关闭）

脚本：`scripts/diag/probe_707_drag_writes_param.py`（真拖动 + 逐步采样 + 阴性对照）

**阳性（`aerbien_3/TouchDrag1`，`offset_y=-40`，真实 pointer 拖动 160px）**：
```
before     touch_drag1=0
step1_y20  0
step2_y40  0.2594
step3_y60  0.7047
step4_y80  1.2832
step5_y100 1.9571
step6_y120 2.6994
step7_y140 3.4907
step8_y160 4.3172   ← 随拖动距离单调递增
```
增量序列 0.26 / 0.45 / 0.58 / 0.67 / 0.74 / 0.79 / 0.83 —— 与
真源 `:699 offsetDragX = offsetDragTargetX + (dx)/offsetX` 的线性关系一致
（`dx/|offset_y|` 累积）。**`:707` 的 setTargetValue 语义真实存在**。

**阴性（把该行 `offset_x/offset_y` 临时改 0，字节备份还原）**：
```
step1..step8  全部 0
判据 FAIL（total=0.0000）
```
⇒ 判据有区分力：没有 offset 时参数纹丝不动，有 offset 时线性递增。

**结论**：`live2ddrag.lua:706-707` 的 `if slot1 then` 是**反编译丢寄存器**
（`slot1` 原值应是按轴选择的 `offsetDragX`/`offsetDragY`），**不是死代码**。
`unknown(:707)` 关闭；400 行拖动行的主参数写入语义成立。

**注意**：探针初版判据「变了没」被阴性对照否决（阴性也有 0.2566 基础噪声，
来自 react_pos/idle 曲线）⇒ 改为「随拖动距离单调递增 且 总变化>0.5」才成立。
这条记下来：**单点前后差不足以证明线性机制，要看单调性**。

### 5.2 这 5 行在当前模型上**实际不可点**（2026-12-12 浏览器实测）

`pizibao_2`（722×828 画布）：
- 29 个 HitAreas 的几何**全部可用**（`__L2_HITGEOM` 返回 29 个）
- 但判定区宽度普遍是 **0.02~4.5 V 单位**（canvas 半宽仅 16）⇒ 亚像素宽
- 1px 细扫全画布 **6452** 个命中点，只落在 **4 个区**上 ⇒ 目标区 `TouchDrag10` 不在其中
- 且同一模型两次跑几何差 3 倍（`touchidle1` 4.5 ↔ 1.5）、命中点 6452 ↔ 0
  ⇒ **运行时几何本身不稳定**

⇒ 「点得到」在这里**不可观测** ⇒ **不能做行为断言**。
⇒ 补通道的意义是**与真源一致**，**不是**修一个用户可见的 bug。

## 6. 判据重建（2026-12-12）

### 6.1 d36 三条（`l2d_selftest.js`）
| 断言 | 判据 | 性质 |
|---|---|---|
| ① | **全库逐 draw 比对**：每个 draw 都过产品出口，与**独立实现**（与产品实现分开写）判定的「是否应纳入」逐个比，mismatch 必须为 0 | 载荷 |
| ② | 执行后 `core.getParameterValueById(pn)` **前后差** == `at.target` | 载荷 |
| ③ | 出口链路通（`applyRet===true` 且 after==wantV） | 载荷 |

**行数据未就绪 ⇒ 三条全判红**（`D36-ROWS-NA`），不再 fail-open。

实测 `pizibao_2`：`ck25`（检查 25 个 draw）、`pt4`（产品出口命中 4 个）、`mm0`（无 mismatch）。
⚠️ 原判据只比「产品出口恰好返回 1 行且字段一致」—— 若产品出口**多筛/少筛**其他 draw
仍会「看起来对」⇒ 同义反复风险 ⇒ 已加严为集合全等。

### 6.2 静态接线脚本 `scripts/diag/verify_click_target_wiring.js`
读源码逐条核对 **9 项**（onUp 分支存在、调用两个出口、出口**带 fromClick=true**、
导出转发第二参、早退条件含 fromClick、过滤器排除 drag、
onUp 分支有**独立**接线计数器 `__l2OnUpClickTargetN`、且该计数器**不**出现在
`_clickTargetApply` 里）。
**自带阴性对照**：去掉 `true` ⇒ ❌ ④ ⇒ EXIT=1；还原 ⇒ PASS。

⚠️ 为什么接线要有**独立计数器**：`__l2ClickTargetN` 在 `_clickTargetApply` 里也自增
⇒ 自检自己调出口时它也会增 ⇒ 不能用它证明「onUp 走通了」。
`__l2OnUpClickTargetN` 只在 onUp 分支自增 ⇒ 才是接线证据（但运行时不可观测，
本项只证明**代码路径存在**）。

### 6.3 阴性对照实测（`pizibao_2`）
| 状态 | 标题关键 | 结果 |
|---|---|---|
| 阳性 | `p36 f0` `b0/A1` `rttrue` `pr1` `RARA` | 绿 ✅ |
| 回退 `!at0.down && !fromClick` → `!at0.down` | `p34 f2` `A0` `rtfalse` `ret:false` | **红** ✅ |
| 恢复 | `p36 f0` `b0/A1` `rttrue` | 绿 ✅ |
| 静态脚本：去掉 `true` | `FAIL：1 条不满足` EXIT=1 | **红** ✅ |
| 静态脚本：还原 | `PASS：接线完整` EXIT=0 | 绿 ✅ |

### 6.4 回归（全部 `p36 f0`）
`wuzang_3` / `qiye_10` / `suweiaitongmeng_3` / `guanghui_7` / `pizibao_2` / `beilaosenlin_2`

## 6.5 第五个真 bug：被 catch 吞掉的拼写错误

新加严循环里写成 `!!(pr && pr.length)`，但变量名是 `_pr` ⇒ `ReferenceError`。
被外层 catch 吞掉 ⇒ **断言数从 36 掉到 16** 才被发现（异常一路冒到 IIFE 顶部）。

⇒ 该循环加 try/catch + 异常留痕（`scanExc` 进标题），
   下一次同类错误不会再被静默吞掉。
⇒ 与 §7 四个 bug 一起 ⇒ **本项目「静默失败」高发点全在「值被读/被调」那一层**。

### 6.6 静态自检审计 `scripts/diag/selftest_static_audit.js` 的 EXPECT 表

它按「族」核定 `assertTotal`，d36 族没进表 ⇒ 报 FAIL（合计 32..33 vs assertTotal=36）。
⇒ EXPECT 加 `d36: 3`、归类循环加 `else if (l.includes("'d36")) k = 'd36';`、
区间口径 32..33 → **35..36** ⇒ 现在 PASS（合计 35..36、assertTotal=36、无未归类断言）。

⚠️ 这条脚本是**自检自身的元审计** —— 加新族时必须同步它，否则它会一直红。

## 6.7 一个把整个排查带偏的坑：**读到了别人的窗口**

现象：改完 `l2d_selftest.js` 后，浏览器标题里的诊断串**始终是旧值**
（`k=0.1479` 恒定、`buildTag` 不出现、`scanStack` 不出现）⇒ 先后怀疑：
磁盘没同步 → 硬链断了 → 浏览器缓存 → 服务器返回旧文件 → 页面加载旧脚本。
（服务器实测确实返回最新版、`incognito` 也一样、新建 profile 也一样。）

**真因**：页面上同时存在**多个** SELFTEST 窗口 —— **审核子代理起的 Edge 不会自清**，
它们的窗口标题里同样含 "SELFTEST"，且带的是**旧脚本**的标题。
而 `read_selftest_title.ps1` 只按 "含 SELFTEST" 过滤、而我用 `Select-Object -Last 1`
取「最后一行」⇒ **随机读到别人的旧窗口**。

⇒ 修法（两处）：
1. `scripts/diag/read_selftest_title.ps1` 改为输出 `PID=<pid>\t<title>`，
   并加 `-ProcId` 参数精确过滤（⚠️ 参数**不能**叫 `$Pid` —— 那是 PowerShell 内置
   只读变量 `$PID` = 当前进程号）。
2. 每次跑之前**先清掉所有 SELFTEST 窗口**，再用 `-ProcId` 精确读本次实例。

⇒ 教训：**验证工具本身要先被验证**。当多个来源能产出同一个「证据」时，
   先证明「我读到的是我自己的产出」，再解释证据。

⇒ 顺带：标题诊断串也瘦了身（只放标量）—— 之前把 chain/ad/as 等大段 JSON 塞进标题，
   Edge 窗口标题有长度上限 ⇒ 尾部被截断 ⇒ 也会造成误判。大块数据一律留在
   `R.info.d36`（`__selftest_out` 的 JSON 里有完整内容）。

## 7. 本轮抓到的四个真 bug（都是「定义存在 ≠ 调用可达」）

1. `window.__l2ApplyDownTarget=(row)=>_applyDownTarget(row)` —— **丢第二个参数**
   ⇒ `fromClick=undefined` ⇒ 恒早退（实测 `rt=false`、core 0→0）
2. `_clickTargetApply` 直接引用 `_applyDownTarget` ⇒ **`ReferenceError: _applyDownTarget is not defined`**
   （`:19547` vs `:12672`，虽同缩进但闭包不可靠）⇒ 改走已注册出口
3. `l2d_selftest.js` 到处用裸 `document.querySelector('canvas')` ⇒ 拿到**别的页面的 canvas**
   （实测其矩形 `0,0,1028,956` 而 Live2D 的是 `297,79,686,787`）⇒ 相对坐标全错
   ⇒ 改 `#l2wrap canvas`（产品侧正确写法见 `index.html:18258`）
4. `__L2_SCREENIN` 的采样步长是 **4px**，而该模型判定区宽 0.02~0.05 ⇒ 直接跨过
   ⇒ 它的 `NO_INSIDE` 是**采样太粗**，不是「区不在画面里」

## 8. 未闭环

- `unknown(:707)`：`:707` 是死代码还是丢寄存器 —— 待活体探针（拖一个 offset 行看 core 是否动）
- `d36` 的「真实点击」不可观测 ⇒ 行为级断言缺位；目前只有载荷级 + 静态接线级
- `localHit` 在自检时刻只覆盖 2~4 个区名（模型有 29~31 个 HitAreas）—— 待查是几何未收敛还是候选池偏窄

## 9. 涉及文件

- `gallery_src/index.html`（`_applyDownTarget`、`__l2ApplyDownTarget`、`_clickTargetRows`/`_clickTargetApply`、onUp 分支）
- `gallery_src/l2d_selftest.js`（d36 族、`assertTotal`=36、canvas 选择器修正、标题诊断串）
- `scripts/diag/audit_reachability.js`（5 条真源判定分支）
- `scripts/diag/verify_click_target_wiring.js`（静态接线，含自带阴性对照）
- `scripts/diag/verify_11_rows_valuechain.js`（6.6 长期判据，EXIT=0）
- `scripts/diag/dump_11_unreachable.js`、`probe_11_relation_and_shape.js`、`probe_hit_coverage.js`、`judge_5_rows_reachability.js`
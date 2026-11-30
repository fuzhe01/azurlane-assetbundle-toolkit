# 目标：以 SIREN 为标尺，把网页端画廊还原到游戏水准

> 立项 2026-11-30。本法是**长期目标**，跨多个会话推进。
> 标尺 = `.diag/ref_siren/SIREN-main`（只读参照，不修改）。
> 判据 = 每条都以「游戏真源（Lua/C#/数据表）」为准，SIREN 只作**已完成度参照**与**实现思路参考**。

## 一、为什么以 SIREN 为标尺

SIREN 是公开项目里互动还原度最高的（用户目视确认「比我们完善太多」），它做对了三件我们没做全的事：

1. **分层清晰**：`dragmachine/`（参数机）+ `interaction/`（状态机）+ `l2d/fx/`（特效层）职责分离，
   每层只做一件事，接口明确。
2. **特效层完整**：氛围层、点击涟漪、调色板、誓约戒指四层全有，我们一层都没有。
3. **出屏区处理正确**：源码明确注释「出屏分区游戏里物理上点不到，画布内采不到落脚点就藏图标」
   —— 我们此前一直想把出屏 drawable 画成可点，方向就是错的。

## 二、能力对照总表（2026-11-30 实测）

| 能力 | SIREN | 我们 | 判定 |
|---|---|---|---|
| 拖拽参数机（offset/smooth/range/parts吸附） | `dragmachine/` 9 文件 | ✅ 29 处命中 | 已具备 |
| 网格命中 hitTest | `interaction/hitTest.js` | ✅ 33 处 | 已具备 |
| type 1/2/3 listener | `machineTrigger.js` | ✅ 已实现（含本轮补的广播） | 已具备 |
| revert_idle / revert_action 回落 | `machineStep.js` | ✅ 已实现 | 已具备 |
| 白黑名单 enable/ignore | `orchestrator.js` | ✅ 已实现 | 已具备 |
| 冷却 limit_time / click_cd | `machineTrigger.js` | ⚠️ click_cd 仅 2 行无承载 | 小缺口 |
| 逐动作转场时长 fades | `actions.js` | ✅ 本轮已补 | 已具备 |
| **氛围层（effect 组常驻叠加）** | `l2d/fx/ambient.js` 4.6KB | ❌ **0 处** | **真缺口** |
| **点击涟漪（三层粒子）** | `l2d/fx/clickEffect.js` 7.6KB | ❌ **1 处（近似无）** | **真缺口** |
| 调色板（colorPatches 染色） | `l2d/fx/palette.js` 3.8KB | ✅ **渲染链已通**（见 §597） | **非缺口** |
| 誓约戒指 Paramring | `l2d/fx/ring.js` 1.5KB | ❌ 参数存在(138模型)但恒 0，无开关 | **真缺口** |
| **交互状态机（有向图）** | `interaction/runtime.js` 24.3KB | ❌ **0 处** | **真缺口** |
| 双形态 changeskin | `l2d/spine/changeskin.js` | ✅ 2 处 | 已具备 |
| 提示图标 l2dui | `interaction/hints/` | 🟡 本轮做了框架（资源+映射+挂载） | 进行中 |
| 下棋 type15/16 | `dragmachine/xiaqi.js` | ⚠️ 2 处（疑占位） | 待核 |
| HUD 参数面板 | `l2d/hud/` | ✅ 7 处 | 已具备 |

## 三、目标拆解（按「影响观感 × 实现代价」排序）

### P0 修正方向错误（先做，成本低）
- **P0-1 出屏区不再强做可点**：按 SIREN 注释与游戏 C# 语义（`GetDragPart` 射线恒过屏幕内坐标），
  出屏 drawable 就是点不到。取消「钳到边缘当可点」的做法，改为**只对屏幕内可见区画提示**。
- **P0-2 提示图标定位改为「可见区」**：图标只画在 `vis=true` 且顶点在画布内的区，
  出屏区不画（与 SIREN/游戏一致）。

### P1 特效层（影响观感最大，SIREN 有我们没有）
- **P1-1 氛围层 ambient**：`effect` 组是游戏里**永远循环叠加**的动画（垂发/布帘微摆）。
  真源：motion3 曲线逐帧采样后直写参数，盖在主动作上（pixi 队列只能播一支，必须自己采样）。
  判据：`zhenzhuhao_2` 等模型播主时，effect 参数应持续非 0 摆动；关掉则静止。
- **P1-2 调色板 colorPatches**：皮肤「配色方案」机制。真源链路：
  `touch_drag8` 完结 → idle8 → BANZI=1 → moc3 点亮 8 个 texture_01 补丁件；
  `touch_drag11/12`、`touch_drag13/14` 是 ±1 双向色轴。
  判据：点染组件后 `getDrawableMultiplyColors` 变化，画面变色。
- **P1-3 点击涟漪**：触点反馈（三层粒子），与判定无关，纯观感。
- **P1-4 誓约戒指**：`Paramring` 覆盖层，与 effect 同机制。

### P2 交互状态机（结构升级，代价大）
- **P2-1 有向图运行时**：SIREN 把 `interaction.json` 实现成显式有向图
  （节点=状态参数值向量，动作=边）。我们现在是分散在各处的隐式状态。
  价值：`state`/`carry`/`pending` 三类状态清晰分离，跨动作保留逻辑不再散落。
  代价：重构面大，需全模型回归。

### P3 剩余小项
- click_cd 承载点（全库 2 行）
- 下棋 type15/16（仅 suweiaitongmeng_3）
- type13 从动轮（仅 qiye_10 / beilaosenlin_2）

## 四、每项的执行模板（沿用项目既有纪律）

```
1. 读真源：Lua/C#/数据表 → 写清语义（不猜）
2. 找 SIREN 对应实现 → 只借思路，不照抄结构
3. 最小改动落地 → 单独开关可关（`window.__l2XxxOn`）
4. 机器判据：阳性样本 + 阴性对照，读载荷不读标签
5. 用户目视确认（视觉最终判据）
6. 文档 §n + 提交 + DoD 六步
```

## 五、当前状态与下一步

```
已完成  P0：提示层只画可见区（含坐标量纲修正、不看可见性）§595
        P1-1 氛围层 effect 常驻叠加  §596
        P1-2 调色板 → 复核为「非缺口」（渲染链本就通）§597
        P1-3 点击涟漪（5 张游戏原版贴图 + 三层粒子）§598
        P1-4 誓约戒指 Paramring 开关  §597
        P0 之前：图标资源/映射表/A1 电视 listener/fades 转场时长
进行中  P2 交互状态机 —— 数据层已落地（interaction.json 264 模型，§599）
        运行时已补 carry（连续摆位）层；state/pending 语义仍走现有 pins
本轮追加（2026-11-30 晚，全量源码对比 DIFF_* 三份 + A/C/D）：
        ✅ A 撤回臆造的「相机任意处拖」（SIREN gestures.js:88-98 必须命中 drawable）§605
        ✅ C 补 palette 调色板控制层（BANZI + touch_drag11~14 三态）§605
        ✅ D 修 carry 落账时机（起播新动作先结算被顶掉的）§606
        ✅ 4x MSAA 软化分屏阶梯（我们独有，SIREN 无；用户目视待确认）§604
        📋 全量对比：docs/DIFF_hittest_drag / DIFF_motion_state / DIFF_render_camera 20261130.md
        遗留真实缺口：同点多机器并行 startDrag / dragScale / fades 复位同窗 / Breath 有意偏离
✅ P3 全部完成：click_cd / type13 从动轮（§607）/ 下棋 type15-16（§608）
剩余方向性事项（非目标内，已记录）：
        分屏正确机制 —— 用户目视「拖拽有效果但不对」，已暂挂（§603）
        须先拿 SIREN 运行时 meshHitTest 证据，不再猜
```

## 六、验证入口（可复用）

| 用途 | 命令 |
|---|---|
| 能力对照复查 | 本文第二节表 + `Select-String` 关键词统计 |
| 图标映射 | `py -3 scripts/diag/build_l2dui_icons.py` |
| 去钳位判定 | `py -3 scripts/diag/audit_unclamp_need.py` |
| A1 判据 | `py -3 scripts/diag/probe_a1_crossframe.py` |
| 部署一致性 | `py -3 scripts/deploy_gallery.py --check` |

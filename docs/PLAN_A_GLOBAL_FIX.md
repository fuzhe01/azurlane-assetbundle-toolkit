# A 方案实施计划：全局修法（待用户确认报告后执行）

> ✅ **2026-12-12 正式废弃（用户拍板）**：本计划不再作为独立待办。
> - 用户后续实际走的是「批 14–17 六层真源还原 + D 系列逐项实现」路线（`PROJECT_STATUS.md §2.14/§2.17~2.21/§2.23~2.27`），
>   本文件的 4 步修法没有整体执行。
> - 其中「页面状态属主统一」的思想**并入 V17 项 1**（符纸根治）执行，见 `docs/PLAN_V17_CLOSURE.md`。
> - 其余步骤由 V16 覆盖或不再需要。保留仅作历史留痕，**勿当现状、勿照此执行**。

## 前提
用户已选 C → 然后 A。C 完成：三审核到齐（audit-tv-data / audit-tv-runtime /
audit-tv-siren），全局根因报告 docs/ROOTCAUSE_20261208.md 已补全运行时实测。

三审核一致修正的数据：
- 豁免集实测 **271 项**（非 281），7 个目标参数**全部不在豁免集**
- 符纸复位硬证据：设 1 → 播 idle21 → t+3s 全清零
- touch_idle23 连点全 noAm，冷却表空 ⇒ 不是冷却挡的，是没动作可播
- d27 target 涨到 8、core 钳在 3；双原因（不在豁免集 + moc3 钳位）
- SIREN 不可盲从（用户纠正：d27=1 点左 SIREN 无反应、游戏有反应）

## 修法 1：补 interaction 导出的交互语义

**目标**：让 `interaction.json` 带上真源的 listener / action_trigger / 区名→动作映射。

**改动文件**：`scripts/build_interaction.py`（或生成 interaction 的脚本）
**数据**：`ship_l2d.lua` 的 99 行 feiteliekaer_4 条目

**新增字段**（每个 area）：
```json
{
  "areas": [{
    "draw": "TouchDrag23",
    "parameter": "touch_drag23",
    "kind": 1, "drag_direct": 0,
    "action_trigger": {"circle":true,"target":1,"type":2},
    "ignore_action": 1, "revert": -1,
    "listeners": [...]   // 从 action_trigger_active / listener_data 反查
  }],
  "global_params": {
    "touch_drag27": {"listener_change": {"TouchDrag23":1,"TouchDrag24":-1}, "range":[-999,999]},
    "touch_drag26": {"listener_change": {"TouchDrag23":1,"TouchDrag24":1}, "range":[0,5]},
    "touch_drag29": {"listener_change": {"TouchIdle23":1,...}}
  }
}
```

**验证**：feiteliekaer_4 的 areas 99 个、global_params 含 27/26/29/30

## 修法 2：统一状态属主

**目标**：页面用一个统一表记录"谁写谁负责"，替代分散的三套机制。

**改动文件**：`gallery_src/index.html`（renderLive2D 内部）

**核心**：建 `stateOwner` Map，key=参数名，value={src, value, persist}
- listener 写入 → owner=listener，用 `__l2DragTarget` 持久值，绕过 moc3 钳位写 core
- 动作曲线写入 → owner=clip，动作结束按 node 落账
- `_writeDefaults` 只清 owner=null 的参数，有 owner 的一律不动

**验证**：
- d27 点击 6 次：target 1→6，core 也能到 4/5（用直写绕过钳位）
- 画面按 moc3 周期 3 = 1-2-3-1-2-3

## 修法 3：修 motion_chain 状态配置

**目标**：符纸注册为持久状态，回落 idle 不清；TouchIdle23 补足 active 条件。

**改动文件**：`scripts/build_motion_chain.py`（或生成 chain 的脚本）

**修**：
- `state_params` 加 `Param163/162/164`（符纸持久状态）
- `switch_params` 移除 `Param163/162`（它们是状态不是开关），加 `Param164`
- `chain` touch_drag6/7/8 的 best 从 idle18 改成**不回落**或回落到不清符纸的 idle
- TouchIdle23 配置 `{action:"idle", target:"idle23", active:{idle_focus:1, ignore:[...]}}`

**验证**：点 touch_drag8 后 Param164=1 且等回落仍=1

## 修法 4：以游戏实测为准验证

**目标**：TV 换台 1-2-3-1-2-3，符纸保留，判定区生效。

**工具**：`scripts/diag/audit_tv_runtime_state.py` 扩展成验收脚本

**验收判据**：
```
d27 右切 6 次 core = 1,2,3,4,5,6（画面 1-2-3-1-2-3）
符纸：点 6→p163=1，点 7→p162=1 p163=1，点 8→p164=1 p162=1 p163=1
      等 12 秒后三个仍=1
TouchIdle23 点击后 group 变 idle23（或按 active 条件正确门控）
```

## 执行顺序
1. 修法 3（motion_chain，数据层，最独立）
2. 修法 1（interaction 导出，数据层）
3. 修法 2（页面状态属主，依赖 1+3 的数据）
4. 修法 4（验收）
5. 每步审核签字，≤3 并发

## 风险与回滚
- 每步前备份产物到 .diag/
- 页面改动走 deploy_gallery 四步收
- 任何回归用 git revert 单步回滚

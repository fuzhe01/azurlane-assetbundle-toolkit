# Live2D 真源清单（Source of Truth Registry）

> **用途**：把所有「游戏真实数据在哪里 / 怎么读 / 语义是什么 / 用什么脚本验证」集中登记。
> 新特性、新 bug、新怀疑，**先查这张表**，不要从零摸索。
>
> **维护规则**
> 1. 每发现一个**新的真源**（或纠正一条已有的），必须在本表增改；
> 2. 每条必须有**可执行的验证脚本**（没有脚本=未证实，标 `⚠️ 未证实`）；
> 3. 被**否证**的字段/假设不要删，移入文末「已否证的假设」，否则下轮会重走；
> 4. 语义有歧义时写**判据**，不写结论。
>
> 创建 2026-11-03（本次会话累计 7 轮取证后整理）。

---

## 一、真源总表（按载体分类）

### A. 游戏配置表 `inputs/azdata/*.json`

| 字段 | 语义 | 规模 | 验证脚本 | 状态 |
|---|---|---|---|---|
| `ship_l2d.json` 35 字段 | 互动区/参数配置主表 | **3900 行**（2026-11-09 S908 换源后；旧写 3900 已过期） | `l2d_field_gap_audit.py` | ✅ |
| ├ **模型覆盖率（外键口径，2026-11-04 定稿）** | 游戏要求互动配置的模型 = **133 个**（`ship_skin_template.ship_l2d_id` 非空）；已完成 **111/133 = 83.5%**；**真缺口 22 个**；另有 **131 个资产模型游戏本来不要配置** | — | `coverage_final.py` | ✅ 覆盖率不是 40% |
| ├ `action_trigger.type` | 触发类型（1=DRAG_TIME / 2=DRAG_CLICK / 6=DRAG_CLICK_MANY / 7=DRAG_LISTENER） | 2147 行非空 | `build_ship_l2d_map.py` | ✅ |
| ├ `action_trigger.action` | 该区**播哪个动作** | 1786 行 | 同上 | ✅ |
| ├ `action_trigger.parameter` | 该区**驱动哪个参数**（与 action 互斥） | 58 行 | `extract_hitareas.py` | ✅ |
| ├ `action_trigger_active.idle` | **播完回落到第几号待机** | 1467 行 | `build_ship_l2d_map.py` → `fallback_idle` | ✅ |
| ├ `action_trigger_active.enable/ignore` | 播放期间哪些动作**可/不可**触发（值是**动作组名**） | 1477 行 | 前端 `_gateBlocked` | ✅ |
| ├ `action_trigger_active.idle_focus` | **未使用** | 164 行 | — | ⚠️ 未接线 |
| ├ `listener_data.change` | **跨状态参数权威表** `[mode, [动作名], 值]` | 60 行 / 22 模型 | 前端 `state_set_by_group` | ✅ |
| ├ `relation_parameter` type101/102 | **X/Y 轴配对**（24/24 严格成对） | 24 条 | `build_ship_l2d_map.py` → `relation.xy` | ✅ |
| ├ `relation_parameter` type103 | **拖动位置→参数值映射曲线**（非线性手感） | 19 条 | → `relation.map {range,values}` | ✅ |
| ├ `relation_parameter` type104 | 回落表的另一种写法（与 `fallback_idle` 36/36 一致） | 36 条 | 不单独接 | ✅ |
| ├ `react_condition` | **当前在第几号待机才可响应**（`idle_on`白/`idle_off`黑） | 38 行 / 6 形态 | 前端 `_reactBlocked`（**仅游戏模式**生效） | ✅ |
| ├ `smooth` | 参数从旧值→新值的**时长(ms)**（100 为默认） | 2496 行 | 前端 `setParamSmooth` | ✅ |
| ├ `revert` / `revert_smooth` | 松手回弹目标值 / 回弹时长（与 smooth 是**两段独立动画**） | 2454 / 2428 行 | 同上 | ✅ |
| ├ `parts_data.parts` | **参数档位序列**（100% 落在 range 内、8.1% 非整数） | 98 行 | `l2d_partsdata_verify.py` | ✅ |
| ├ `react_pos_x/y` | **点击反应目标值**（103 行**全部无 action** ⇒ 只用于「不播动作的区」） | 103 行 | `l2d_reactpos_truth_hunt.py` | ✅ |
| ├ `drag_direct` | 拖拽方向约束 0双向/1仅X/2仅Y（**0 是有效值，不能按非零过滤**） | 273 行 | `build_ship_l2d_map.py` | ✅ |
| ├ `range_abs` | 1=绝对值域 / 0=相对（影响拖动夹紧） | 2200 行 | 同上 | ✅ |
| ├ `ignore_action` / `ignore_react` | 1=不播动作 / 不触发反应 | 2318 / 2371 行 | 前端 `_ignoreReact` | ✅ |
| ├ `limit_time` | 点击冷却（秒） | 1974 行 | 前端 `_coolBlocked`（**仅游戏模式**） | ✅ |
| ├ `gyro` / `gyro_x/y` | 陀螺仪驱动（`gyro=1`）+轴 | 14 行 / 6 模型 | 前端 `gyroTable`（**鼠标映射伪造**） | ✅ |
| └ `offset_x/offset_y` | 拖动灵敏度（拖多少像素=1 参数单位） | 144 / 217 行 | 前端 `onMove` | ✅ |
| `ship_skin_template.json` | `skin_id → painting`（模型 key）唯一权威映射 | 2871 行 | `build_ship_l2d_map.py` | ✅ |
| `azdata_ship_data_*.json` | 舰船属性/统计（`build_ship_meta.py` 的唯一输入） | 3.7M / 6.5M | `check_inputs.py` | ✅ |

⚠️ **`inputs/azdata/` 是承重资产**：社区快照会滞后、游戏配置包 `sharecfgdata/*` 为自定义加密
**无法本机重取** ⇒ 误删不可复原。台账 `MANIFEST.json`，校验 `check_inputs.py`。

### B. Unity 源包 `files/AssetBundles/live2d/<模型>`（**MonoBehaviour 类**）

**铁律：类名必须从 `MonoScript.m_ClassName` 取，不能按组件字段猜。**
读取入口：`scripts/extract_l2d_runtime_meta.py`（一次性提取到 `l2d_runtime_meta.json`）。

| 类 | 携带的真源 | 规模 | 状态 |
|---|---|---|---|
| `Live2dChar` | 拖拽手感 `DragRateX/Y`、`DampingTime`、`ResponseClick` | 264 模型 | ✅ 已提取 |
| ├ `DragRateX=5.0` / `DragRateY=3.0` / `ResponseClick=1` | **264/264 全同** ⇒ 全局常量，可写死 | — | ✅ |
| └ `DampingTime` | **258 个=0.3 / 6 个=0.15** ⇒ **唯一逐模型差异** | 264 | ✅ 前端 `tau` |
| `CubismLookParameter` | **头/身/眼三层跟随的 Axis+Factor** | 263 模型 / 1552 条 | ✅ |
| └ 标准形态 | `ParamAngleX/Y`=30、`ParamBodyAngleX/Y`=10、`ParamEyeBallX/Y`=1 | 同上 | ✅ |
| `CubismDisplayInfoParameterName` | **参数官方中文名**（如 `Param9='下臂旋转'`） | 109 模型 / 42167 条 | ✅ 面板已用 |
| `CubismDisplayInfoPartName` | **部件官方中文名**（如 `Part225='口红 留下吻痕'`） | 109 模型 / 14500 条 | ✅ 面板已用 |
| `CubismCriSrcMouthInput` | 口型：`AtomSourceName='CRIWARE/cv'`、`Gain=4.0`、`Smoothing=0` | 264/264 全同 ⇒ 常量 | ✅ 前端 WebAudio |
| `CubismMouthController` | `BlendMode=0` | 264/264 全同 ⇒ 常量 | ✅ |
| `CubismPhysicsController` | 物理（`physics3` TextAsset，源包唯一 TextAsset） | 264/264 模型 | ✅ 已导出并生效（`physics3.json`） |
| `CubismRaycastable` | **游戏真实交互区**（射线机制） | **4491 区 / 264 模型**（本轮实测） | ✅ `extract_hitareas.py` |
| `CubismPartColorsEditor` | 逐部件颜色 | **30389 实例 / 257 模型** | ⚠️ **实测全为默认值，无数据** |
| `CubismEyeBlinkParameter` / `CubismMouthParameter` | **Groups 参数名单**（纯标记组件，真名在宿主 GameObject 上） | **39 / 155 模型** | ✅ `extract_group_truth.py` → `.diag/group_truth.json` |
| ├ `BlendMode` / `EyeOpening` | 眨眼混合模式与开合度 | **39/39 全同 = 2 / 1.0** ⇒ 常量，web 端无此层，**不导出** | — |
| `CubismMaskTexture` | 遮罩 RT 参数 `_size=2048` / `_subdivisions` / `_renderTextureCount` | 12 模型（逐模型变化） | ⚠️ **不导出**：web vendor 用 pixi masking，不消费这些 Unity RT 参数 |
| `CubismExpressionController` / `CubismFadeController` / `CubismMaskController` | `ExpressionsList` / `CubismFadeMotionList` / `_maskTexture` | 156 / 156 / 259 模型 | ⚠️ **资产里没有载荷**：PPtr 全为 `{m_FileID:0, m_PathID:0}` 空引用，且 bundle 内无任何 `*List`/ScriptableObject 对象 ⇒ web 端无法还原，闸门放行 |
| `ship_skin_expression_ex.json`（**配置表**） | 带条件的表情序列（`[[1100,"3||4"]]`） | 385 键 | ✅ 已定位，待接 |
| `AssetBundles/paintingface/`（**Unity 源包**） | **表情贴图**（Texture2D 名 = 纯数字编号 "1".."N"） | **2261 bundle / 13959 张** | ✅ `extract_paintingface.py` → `Output/Paintingface/` |
| **`live2ddrag.lua`**（游戏 Lua 业务层） | 判定区的全部行为：点击/拖拽/参数/冷却/门控 | **1547 行** | ✅ 已读（`lua_mechanism_extract.py`） |
| **`CN/mgr/live2dmgr.lua`** / **`loadlive2drequestpackage.lua`** | 模型加载入口（`getAssetAsync` → `Object.Instantiate`） | 27 / 22 行 | ✅ 已读 |
| **`libil2cpp.so` + `dump.cs`**（C# 实现真源） | `Live2dChar` / `CubismRaycaster` / `CubismRenderer` 的**函数体** | 121.9MB so + 42MB dump.cs，**136666 方法** | ✅ 已能从模拟器 APK 取并反汇编 |
| **`getDrawableDynamicFlagIsVisible`**（可点判据真源） | 每个 drawable 的逻辑可见性 | 264 模型全有 | ✅ 已测（两模型：随动作变化 0~14 个，与 opacity 完全同步，与几何无关） |
| **motion 内表情参数**（真源，替代 `.exp3`） | `ParamEyeSmile / ParamMouthForm / ParamBrow*` 的曲线 | **263/264 模型**（99.6%） | ✅ 已在 `motion3.json` 里（`expr_number_scope.py`） |
| `ship_skin_expression.json`（**配置表，非 bundle**） | **表情真源**：什么状态用第几号表情 | **1965 键 / 199 个模型命中** | ✅ 已定位，待接（`D:\AzurLaneData\CN\ShareCfg\`） |
| `CubismParameter` / `CubismPart` / `CubismDrawable` / `CubismRenderer` | 容器类，**真名挂在 GameObject 上**（组件自身 `m_Name` 为空） | — | ✅ |

### C. Unity `AnimationClip`（动作曲线）

| 数据 | 位置 | 语义 | 状态 |
|---|---|---|---|
| `m_ClipBindingConstant.genericBindings[i].path` | = **crc32** 值（**不是路径文本**） | 需反查 | ✅ |
| `"Parameters/<名>"` 的 crc32 | → `Target=Parameter` | 参数曲线 | ✅ 23,326 绑定 |
| `"Parts/<名>"` 的 crc32 | → `Target=PartOpacity`（部件可见性） | **实测源包 0 条** ⇒ 部件可见性**不走 clip** | ✅ `l2d_parts_in_all_containers.py` |
| 三容器 vs bindings 对齐 | `m_StreamedClip.curveCount` + `m_DenseClip.m_CurveCount` + `len(m_ConstantClip.data)` == `len(genericBindings)` | **55/55 全部对齐** ⇒ bindings 下标空间可信，无遗漏 | ✅ `l2d_parts_in_all_containers.py` |
| `CubismPart.Opacity` 初始值 | 「默认哪些部件可见」的候选真源 | **310/310 全部 = 1.0** ⇒ **不承载**「默认隐藏」信息 | ✅ 已否证 |
| `m_MuscleClip.m_LoopTime` | **`Meta.Loop` 的真源** | 逐条一致 55/55 | ✅ `l2d_loop_truth.py` |
| `m_ConstantClip.data` | **定值曲线**（整段保持某值） | 见 `CONST_SKIP_PARAMS` | ✅ |
| `m_AnimationClipSettings` | **空对象**（不是 loop 来源，查它会得出假结论） | — | ⚠️ 已否证 |

⚠️ **定值曲线的排除集是承重的**（`scripts/extract_motions.py` 的 `CONST_SKIP_PARAMS` +
动态 `interactive_params_for(model)`）：
- **排除**「玩家能点的互动参数」（`ship_l2d` 里 `draw_able_name` 非空）→ 否则「动作前穿丝袜、播动作变光腿」
- **排除** `KissShow` / `ButtHeart1`（`listener_data` 明确表态的状态量）
- **绝不排除**姿势参数（`ParamAngle*`/`ParamBodyAngle*`/`ParamEyeBall*`/`ParamNeck*`/`ParamMouth*`…）
  —— 它们的定值就是各待机变体自己的构图

### D. 运行时（vendor + 页面）

#### D-0. ★**索引空间审计结论**（2026-11-03，`l2d_index_audit.py` / `l2d_savedparams_order.py`）

**所有索引空间都「不满足 `ids[i] == 'Prefix'+i`」**：
```
partSeq   2/310 一致（0.7%）  ← _partIds[0]='Part406'
paramSeq  4/582 一致（0.7%）  ← _parameterIds[0]='Param494'
```

**但反函数是完全一致的**（抽查 200 个，0 处不一致）：
```
getParameterIndex(_parameterIds[i]) === i   ✅
getPartIndex(_partIds[i]) === i             ✅
```
⇒ **结论：`ids[]` 的顺序是「任意」的，但「名字 ↔ 下标」双向映射可靠。**
  **正确写法永远是「名字 → 反查下标」，绝不能用下标猜名字。**

**`_savedParameters` 同序性（最关键）**：
```
6/6 通过：设唯一值后，saved[getParameterIndex(name)] 才是变的那个槽位
```
⇒ **`_savedParameters[getParameterIndex(p)] = v` 是正确的**。
⚠️ **探针陷阱**：`coreModel.update()` **不触发** `saveParameters()`
   （后者在 vendor `internalModel.update()` 里）⇒ 验证存档必须**显式调** `core.saveParameters()`，
   否则存档永远不变，会得出「不同序」的**假阴性**（我踩过一次）。

**`parentPartIndices` 值域**：`[6, 309]`，**无负数、无 0**
（历史注释说「-1 表示无父部件」，本模型未出现；但代码仍应判 `>=0` 保底）。

#### D-1. `Groups`（分组信息）**在游戏数据里不存在**

| 检查 | 结果 |
|---|---|
| 源包 TextAsset | **只有 `physics3` 一个**，**没有 model3.json** |
| `CubismModel` 组件字段 | 只有 `_moc`，**无 Group 字段** |
| moc3 里的参数组/部件组 section（23–26） | **不存在** |
| moc3 字符串池 `EyeBlink` / `LipSync` / `Group` | **0 次** |
| moc3 字符串池 `AngleX` | 2 次，但都是 **`ParamAngleX` 的子串**（`l2d_moc3_group_context.py` 已定位） |

⇒ **游戏数据不含分组**。当前产物的 5 个 Groups 是：
- `AngleX/Y/Z`：`reconstruct_live2d.py` **硬编码**
- `EyeBlink` / `LipSync`：`fix_model3.py` **硬编码**

这 5 组是 **Cubism 通用约定**（不依赖模型），所以硬编码**是正确的做法**，不是缺陷。
⚠️ 若要「真源驱动」，唯一可能来源是**游戏代码**（il2cpp），不在资产里。

| 数据 | 位置 | 语义 | 验证 |
|---|---|---|---|
| `core._partIds[n]` | 运行时 | **`_partIds[0]='Part406'`，≠ `Part0`**（0.7% 顺序率） | `l2d_index_audit.py` |
| 部件名取法 | — | **必须 `core._partIds[parentPartIndices[i]]`**（空值无 0/负数，但仍判 `>=0`） | 同上 |
| `core._savedParameters[ix]` | 运行时 | `loadParameters()` 每帧从此**复原** ⇒ 只写当前值等于白写；**同序 6/6 成立** | `l2d_savedparams_order.py` |
| `saveParameters()` 触发点 | vendor | **`coreModel.update()` 不触发**，只有 `internalModel.update()` 会调 | 同上 |
| `FocusController.focus/update` | vendor | **无输入时 target 不变 ⇒ 参数保持**（触屏语义） | `l2d_look_leave_probe.py` |
| `Cubism4InternalModel.update()` 顺序 | vendor | `motionManager.update` → `saveParameters` → `eyeBlink` → `updateFocus` → `breath` → `physics` → `pose` → `beforeModelUpdate` → `model.update` → `loadParameters` | `read_update_order.py` |
| `UpdatePriority` | PIXI | NORMAL(0) → INTERACTION(50) → HIGH(25) → LOW(-25) → UTILITY(-50)，**数值大的先跑** | `l2d_look_clean_ab.py` |
| Tick 写入时序 | 页面 | 跟随用 **UTILITY(-50)** 才能排在 6 个 LOW 写者之后 | §195 |

### F. **待机变体构图参数的「曲线覆盖矩阵」**（T3 的根因，2026-11-03）

**机制**：Cubism motion 是**叠加/保持**语义 —— 动作只写自己曲线覆盖的参数，其余**不动**。
⇒ 某待机若**没有**某构图参数的曲线，该参数就**保持上一个动作的值**。

`ougen_8` 实测矩阵（`l2d_param91_97_matrix.py`）：

| 待机 | P91 | P97 | P352 | P494 | P500 | 说明 |
|---|---|---|---|---|---|---|
| `idle` | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 全量覆盖（安全） |
| `idle8` | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 臀部特写构图 |
| `idle9` | 1.00 | 1.00 | 1.00 | 1.00 | **1.00** | 臀部特写构图（P502/506 也=1） |
| `idle10` | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 覆盖 |
| `idle12` | 0.00 | 0.00 | 0.00 | 1.00 | 1.00 | 覆盖 |
| `idle13` | 0.00 | **—** | 0.00 | 1.00 | 1.00 | **缺 P97** |
| **`idle2/3/4/6`** | **—** | **—** | **—** | 1.00 | 1.00 | **缺 P91/P97/P352** ⚠️ |
| **`idle5/7/11`** | **—** | **—** | 0.00 | 1.00 | 1.00 | **缺 P91/P97** ⚠️ |

**⇒ 播 `idle2/3/4/5/6/7/11/13`（8 个）时，若前一个是 `idle9`，`Param91/97` 保持 1**
⇒ 臀部特写件继续显示 = **T3「被遮挡」的根因**。

⚠️ **这个缺口不是本轮修复引入的**：对比改动前备份（`.diag/_motion_bak_20261103_145433`）
与当前产物，「缺 P91/P97 的 (待机,参数) 组合」**15 个完全一致**（`l2d_before_after_91.py`）
⇒ **原有缺陷**，与 §191 的 `CONST_SKIP_PARAMS` 改动无关。

**修法候选**（未实施，见 TODO T3）：
1. 给缺曲线的待机补定值曲线 —— 但会**改变源模型构图**，需谨慎
2. 前端「切变体时清零上一变体的非零构图参数」—— 但 §134 记载 `_writeDefaults`
   因清掉 idle9 自己的构图被删过一次，要区分「清别人的」与「保自己的」
3. 按 §2.5 的 `change_in`/`change_out`（空 clip + WriteDefaultValues）——
   与另一会话正在改的 `saveParameters` 拦截重叠，需协调

### E. 产物与会话层

| 文件 | 内容 | 生成脚本 |
|---|---|---|
| `Output/gallery_v2/l2d_runtime_meta.json` | 上表 B 类全部（`char`/`look`/`params`/`parts`/`gyro`） | `extract_l2d_runtime_meta.py` |
| `Output/gallery_v2/ship_l2d_map.json` | 上表 A 类映射后的互动条目 | `build_ship_l2d_map.py` |
| `Output/gallery_v2/costume_params.json` | 换装面板条目（**`label` 已填官方中文名**） | `build_costume_params.py` |
| `Output/gallery_v2/anim_state.json` | `AnimatorController` 的 `dispatch`（ActionId/idle→状态名） | `extract_anim_state.py` |
| `Output/Live2D/<模型>/motion/*.motion3.json` | 动作曲线（含定值段） | `extract_motions.py` |

---

## 二、四条「保证细节正确」的方法（落地版）

### 方法 1｜输入语义对齐（鼠标 ≠ 触摸）

**问题**：鼠标有 `pointerleave`，触屏没有。
**实例**：三层跟随原本在 `pointerleave` 归零 → 鼠标移出画布角色闪回。
真源（`FocusController`）语义是**保持**。
**做法**：
- 凡是「用鼠标模拟触摸」的映射点，都问：**游戏里触摸结束/取消时是什么状态？**
- 已建行为标记 `window.__l2LookLeaveBehavior='hold'` 供探针读取
- 回正手段必须显式保留（此处=关闭「鼠标跟随」开关，且要归零**三层**）

### 方法 2｜判据必须落在渲染效果，且必须排除噪声

**三个已踩的假绿灯**（全部记在 §195）：
| 错误做法 | 症状 | 正解 |
|---|---|---|
| `canvas.toDataURL()` 截图 | 5 帧全同 | WebGL 无 `preserveDrawingBuffer` ⇒ 用 CDP `Page.captureScreenshot` |
| 截整页 | 实验/对照都在变 | `clip` 只截画布 |
| 只比哈希 | 抗锯齿抖动让哈希变 | 算**像素差异率** |
| **没停 ticker** | 呼吸/物理噪声伪装成参数效果（Param102 假 28.39%） | **`ticker.stop()` + `core.update()` + `renderer.render()`** |

**标准探针骨架**（可直接复制 `l2d_manual_param_pixel.py`）：
```
① ticker.stop()
② setParameterValueById(P, v) + 改 _savedParameters[ix]
③ core.update() + renderer.render(stage)
④ CDP Page.captureScreenshot(clip=画布)
⑤ 算像素差异率；阈值 0.2%
⑥ 必须有阴性对照（已知会变的参数 / 关掉开关）
```

### 方法 3｜索引空间必须验证，不能假定

**已踩两次**：`_partIds[0] ≠ 'Part0'`（部件名连错两轮）、`m_ClipBindingConstant.path` 是 crc32 不是路径。
**做法**：任何「用下标当名字」的地方，**先打印前 10 个**验证。
已建检查：`l2d_stock_drives.py` 的第 ① 段就是「部件索引映射验证」。

### 方法 4｜真源优先，但要找对表

**三次「查错地方⇒假结论」**：
| 我查的 | 真相 | 教训 |
|---|---|---|
| `m_AnimationClipSettings`（空） | `m_MuscleClip.m_LoopTime` | 查错字段 |
| `ship_l2d` 字段里的 react_pos | 103 行**共现关系**（全部无 action） | 查错表 |
| `Part{n}` | `_partIds[parent[i]]` | 查错空间 |

**`ship_l2d.json` 不是唯一真源**。已出过关键证据的还有：
Unity 类 / vendor 源码 / moc3 字符串池 / 部件中文名 / `AnimatorController` / 产物 JSON。

### 方法 5｜语义只能从配置表取，不能从 moc3 反推（2026-11-18，`ougen_8` 教训）

**事故**：`ougen_8` 的分屏参数，真源写着 `TouchDrag20 → MoveCamera → offset_x=200`，
页面手写表却用了 `Param373`——那是从 moc3 的 582 个参数里暴力扫描挑出来的。

当时的"验证"是：`Param373` 0→20 时 `FanMeng` 顶点 x 从 18.17 单调移到 −24.73。
**这个判据通过了，但结论是错的**：`MoveCamera` 同样满足"顶点单调移动"，
而它驱动 600 件（整幅画面），`Param373` 只驱动 4 件（一条遮罩边）。
只有看图才分得开——`MoveCamera` 让画面真的分成左右两块，`Param373` 只是遮住角色露出背景。

**规则**：
```
moc3 能回答「这个参数驱动什么」
moc3 不能回答「这个参数是什么」
```
凡「这个参数是干什么的」，必须先查 `ship_l2d.json` 里该皮肤的对应行。
只有在真源**确实无配置**时才允许反推，且此时判据必须包含**画面级**验证。

**理由链**：`MoveCamera` 被漏掉是因为它名字像"相机"、`range=[-1,1]` 只有 3 档，
不符合"内部参数"的预期；而 `Param373` 数字命名"看起来像"美术内部参数。
**名字的直觉是反证据，不是证据。**

### 方法 6｜前端手写表必须与数据管线同等待遇（2026-11-18）

**事故**：数据管线有完整审计（字段级逐行比对），
但 `COSTUME_DRAG` / `STATE_TOGGLES` 是 `index.html` 里的**手写常量表**，
不经过管线 ⇒ **任何管线审计都看不见它** ⇒ `ougen_8` 漏了两个月。

审计后发现手写表里共 6 条有效条目，**3 条无真源出处**：
```
COSTUME_DRAG['ougen_8']    = 'Param373'      ❌
STATE_TOGGLES['ougen_8']   = 'touchdrag17'   ❌  （合法写法是 TouchDrag17 驼峰 / ShoseOff 参数名）
STATE_TOGGLES['aersasi_2'] = 'touchdrag1'    ❌
```

**规则**：每张前端手写表的每个条目，**必须在注释里写明真源出处**
（skin id + 该行的 `parameter` 或 `draw_able_name`），并由脚本自动核对：
```
py -3 scripts/diag/audit_todo123.py     # 现成实现，逐条回真源
```
新增/修改手写表时先跑它，红的不许提交。

### 方法 7｜判据必须落到「画面」，不能停在「参数动了」（2026-11-18）

`ougen_8` 那次"验证通过"的判据是「顶点 x 单调线性移动」。
这个判据**任何驱动面够大的参数都能通过**，没有区分力。

**三档判据强度**：
```
弱  「参数值变了」              → 只能证明写入成功，不能证明语义对
中  「顶点/不透明度变了」        → 能证明参数有效，不能证明是那个机制
强  「画面呈现出预期形态」       → 唯一能证明语义的判据
```
凡涉及"这个参数/机制是干什么的"，判据必须到**强**。
工具：官方 Cubism Web Framework PoC（`scripts/diag/poc_g19_steps.py` 同族），
它是与本项目**完全独立**的第二实现，可做画面级真值对照。

### 方法 8｜改参数选型前先查历史；验收必须含「功能完整性」（2026-11-19）

**事故**：`ougen_8` 分屏在 2026-11-18~19 被连改两轮，全部误判、全部撤销：

| 轮 | 改法 | 误判依据 | 实际后果 |
|---|---|---|---|
| 1 | `Param373` → `Param162` | 截图见斜线切分，以为是分屏 | Param162 是**整幅旋转** |
| 2 | 接官方 framework iframe | PoC 下 MoveCamera 真分屏 | 面板降级成**单一 idle8 查看器**，55 个动作组/判定区/交互全丢 |

**而正确答案一直在历史里**：`git show c47cf59` 的注释原文已写明
`Param373` 是唯一正确参数，并**明确排除** `Param147/148/149/162`
（"整模级相机参数，拖动会整模提亮"），我在第二轮里把已被排除的参数又当成新发现。

**规则 1：参数选型先查历史**
```
git log --all --oneline -S"<参数名或配置片段>" -- <file>
git show <commit> -- <file>          # 读当时的取舍与排除理由
```
若历史已定案，推翻必须在文档里**逐条反驳原理由**，不能只说"我这次测出不一样"。

**规则 2：渲染类改动的验收必须三维同时满足**
```
① 画面正确     视觉判据（截图对比）
② 功能完整     动作组数 ≥ 原值、判定区可点、面板控件在
③ 交互可用     拖动/点击有响应
```
本轮两次误改**只做了 ①**。特别是换渲染栈这类大改，
"画面变好但功能变少"是最典型的陷阱——必须量化对比改动前后的动作组数/控件数。

---

## 三、改动前的「影响面检查清单」

改任何参数/机制前，先回答这 5 问（**这是「修一个坏一个」的解药**）：

1. **谁和它有交集？** —— 它的驱动 drawable 集，与哪些**其它参数**的驱动集重叠？
   （有交集 ⇒ 可能该联动，或可能互相覆盖）
2. **它被谁写？** —— 动作曲线 / `stateTick` / `costumePins` / `COSTUME_FOLLOW` / 存档
   （多写者 ⇒ 需要单一写入点）
3. **它有对应的「真源表态」吗？** —— `listener_data` / `action_trigger` / `draw_able_name`
   （没有 ⇒ 多半是内部派生参数，不该当互动参数）
4. **改动会不会影响「保持语义」？** —— Cubism motion 是**叠加/保持**语义：
   动作只写自己曲线覆盖的参数，其余**不动**。删一条定值曲线 = 让该参数开始「保持上值」，
   可能显示上一个待机的构图件（T3 就是这么来的）。
5. **怎么证明没坏？** —— 零回退脚本优先（`l2d_motion_diff_verify.py`），
   其次像素差异率对照，最后才看参数回读。

---

## 四、已否证的假设（**不要重走**）

| 假设 | 否证依据 | 日期 |
|---|---|---|
| `physics3` 的 Inputs/Outputs 读不出（空） | 实测 34 组/63 入/79 出，**读法错** | 2026-11-03 |
| 物理没在运行时生效 | `im.physics` 存在，阶跃驱动 20 个输出 | 2026-11-03 |
| `CubismPartColorsEditor` 携带额外颜色 | 310/310 全默认值 | 2026-11-03 |
| `Meta.Loop` 是按名字推断（非真源） | 读的是 `m_MuscleClip.m_LoopTime`，55/55 一致 | 2026-11-03 |
| `parts_data.parts` 是「部件索引/多部件联动」 | 100% 落在 range 内、8.1% 非整数 ⇒ **参数档位序列** | 2026-11-03 |
| `react_pos` 是跟随增益 / 画布坐标 / 拖动灵敏度 | 与 Factor 8等23不等；量级 -42~144；与 offset 同现 0/103 | 2026-11-03 |
| `Param102【丝袜切换】` 有 28.39% 的视觉效果 | 扫全部 21 档位 **0 变化** ⇒ 那次是**没停 ticker 的噪声假绿** | 2026-11-03 |
| `touch_drag1/2/3` 有「穿/不穿丝袜」两套 AnimationClip | 源包里各只有 **1 个** clip、无变体 | 2026-11-03 |
| 源包里丢了 `Parts/`（PartOpacity）曲线 | 源包 `Parts/` 绑定实测 **0 条**；且三容器合计==bindings 55/55 对齐 ⇒ 下标空间无遗漏，**本来就没有** | 2026-11-03 |
| `CubismPart.Opacity` 初始值承载「默认哪些部件可见」 | 310/310 **全部 = 1.0** | 2026-11-03 |
| 部件曲线可能藏在 Streamed/Dense 容器里（我漏查） | 三容器合计与 `genericBindings` **55/55 严格对齐**，无一例外 | 2026-11-03 |
| `Param500` 影响「左手臂/体后发/腿环」 | 用错 `Part{n}` 映射；真值是 `Part264 全丝袜` 等 | 2026-11-03 |
| 旧待办「physics3 绑定读不出」是资产缺口 | 是**读法错误**，不是缺口 | 2026-11-03 |
| `CubismHitDrawable` 是 C4 判据载体 | 全量 264 包 **0 实例**；类定义只有 `[Name]` + `[.ctor]`（`c4_hitdrawable_scan.py`） | 2026-11-04 |
| `RaycastDrawable` 是 Azur Lane 自写方法 | 它在**官方** `CubismRaycaster` 方法表内（typedef#13999） | 2026-11-04 |
| `getDrawableDynamicFlagIsVisible` 是命中判据 | 它是**渲染**判据；`Touch*` 静止态 false 是设计，照搬 ⇒ 44→10 | 2026-11-04 |
| 「框在画布内」可替代 `MeshRenderer.enabled` | **用正确 ppu 实测 44→11，Δ=-75%**（`c4_ppu_truth.py`） | 2026-11-04 |
| `im.settings.pixelsPerUnit` 能读 ppu | 该字段**不存在**，读到 `None`；真值是 **`im.pixelsPerUnit = 280`** | 2026-11-04 |
| `ship_l2d.json` 的 `mode` 是 Touch/Drag 分类 | 6 组跨 mode 重复（`c4_mode_vs_touchdrag.py`） | 2026-11-04 |
| `parts_data` / `react_condition` 能解释 C4 | 分别只有 98 / 38 行，语义是参数档位 / 待机态门控 | 2026-11-04 |

---

## 五、维护检查（每次收尾跑）

```powershell
# 1) 真源输入完整性（承重资产）
py -3 scripts/diag/check_inputs.py

# 2) 本表里每条「验证脚本」是否还能跑（至少 import 成功）
#    （新增真源时必须补这一条）

# 3) 已否证表是否需要追加本轮新否证的假设
```

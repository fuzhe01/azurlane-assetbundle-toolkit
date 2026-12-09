# Live2D 还原单一数据流方案

> 设计于 2026-12-09。依据 `docs/LIMITATIONS_LIVE2D.md` 的断链分析。
> 核心：从 6 份互相漂移的数据 → 1 份自洽的 `l2d_behavior.json` + 生成时校验。

---

## 一、目标

**让「页面能不能正确还原游戏」变成一个可自动验证的问题，而不是靠用户目视。**

三个可测判据：
```
① 覆盖完整性：真源里每一条 action_trigger / listener_data / state_sets
              都在 l2d_behavior.json 里有对应的可执行描述（0 遗漏）
② 语义正确性：每个描述项都能追溯到真源的具体行号与字段
③ 运行时一致性：页面消费后，参数实际值 == 描述的期望值（自动化回归）
```

---

## 二、数据模型：`l2d_behavior.json`

### 2.1 从「按表分片」改为「按区（drawable）聚合」

**现状**：一个区（如 `TouchDrag25`）的信息散在 4 个文件里
```
ship_l2d_map.json      → kind / param / at / range / mode / ignore_action
motion_chain.json      → state_params / state_set_by_group（按参数聚合）
interaction.json       → clips[g].state（按动作聚合）
STATE_TOGGLES（运行时） → trigger / id / onV / offV / dur / blend
```

**新模型**：一个区 = 一个自洽的对象
```json
{
  "draw": "TouchDrag25",
  "source": { "file": "ship_l2d.json", "id": 40314325, "line": null },
  "geometry": {
    "kind": "circle",
    "hitArea": "same_as_drawable"
  },
  "trigger": {
    "type": 2,
    "typeName": "DRAG_CLICK_ACTION",
    "ignoreAction": true,
    "focus": false,
    "down": false,
    "time": null,
    "clickCd": null
  },
  "effects": [
    {
      "kind": "state_toggle",
      "param": "touch_drag25",
      "onValue": 1,
      "offValue": 0,
      "startValue": 0,
      "mode": 1,
      "blend": "Override",
      "smoothMs": 100,
      "source": "action_trigger.circle + parameter + range"
    }
  ],
  "activeWhen": {
    "idle": null,
    "enable": null,
    "ignore": null,
    "reactCondition": null
  }
}
```

**关键改进**：
```
· 一个区一行，所有信息在一处 —— 不再需要跨 4 个文件对照
· 每个字段带 source（真源行号/字段名）—— 可追溯到游戏配置
· effects 是数组 —— 一个点击可以有多重效果（状态切换 + 播动作 + 写参数）
· 生成时就能算出"这个区点了会发生什么"，不依赖运行时拼装
```

### 2.2 动作侧：`motions` 段

```json
{
  "motions": {
    "touch_drag6": {
      "duration": 1.267,
      "source": "motion/touch_drag6.motion3.json",
      "curveParams": ["Param163", "Param167", "Param169", "..."],
      "endState": { "Param163": 1 },
      "carry": { },
      "fallback": { "group": "idle21", "source": "action_trigger_active.idle" }
    }
  }
}
```

`endState` 是**动作结束时每个参数的末值**（从 motion3.json 的曲线直接读出），
不再需要 `interaction.json` 单独存一份。

### 2.3 跨动作状态：`stateParams` 段

```json
{
  "stateParams": {
    "Param163": {
      "writtenBy": ["touch_drag6", "touch_drag7", "touch_drag8"],
      "endValues": { "touch_drag6": 1, "touch_drag7": 1, "touch_drag8": 1 },
      "reason": "动作曲线写末值，跨动作保留",
      "source": "motion3.json 曲线末值 + 无 state_sets"
    }
  }
}
```

**这张表自动生成**：扫所有 motion3.json，找出「末值非零 且 被交互动作写入」的参数。
不需要人工判断「哪些是状态量」。

---

## 三、生成流程：三步 + 三道闸

### 步骤 1：`build_l2d_behavior.py`（纯真源 → 行为描述）

```python
输入：
  inputs/azdata/ship_l2d.json          （区定义 + action_trigger）
  Output/Live2D/<model>/motion/*.motion3.json （曲线末值 + 时长）
  Output/Live2D/<model>/*.moc3         （参数表 + drawable 表）
  Output/Paintings_v2/face_slots.json  （贴片槽位 + 原图尺寸）

输出：
  Output/gallery_v2/l2d_behavior/<model>.json

生成规则（每条都可追溯到真源）：
  · 区 → trigger：从 action_trigger.type 映射到类型名
  · 区 → effects：
      action 非空        ⇒ { kind:"play_motion", group: action }
      action=="idle" 且 ata.idle>0 ⇒ { kind:"play_motion", group:"idle"+N }
      at.circle + param  ⇒ { kind:"state_toggle", param, onValue: at.target, offValue: range[0] }
      listener_data.change ⇒ { kind:"listener", changes: [...] }
  · 动作 → endState：扫 motion3.json 所有曲线，取 Segments 末值
  · 动作 → fallback：action_trigger_active.idle
  · stateParams：endState 非零 且 被 ≥1 个交互动作写入
```

### 步骤 2：`validate_l2d_behavior.py`（三道闸）

**闸 1：覆盖完整性**
```
对真源每一条有 action_trigger 或 listener_data 的行：
  必须在 l2d_behavior 里有对应区对象，且有 ≥1 个 effect
遗漏 ⇒ 非零退出，列出所有遗漏的 (draw, id, 原因)
```

**闸 2：语义自洽**
```
· 每个 play_motion 的 group 必须在本模型 motionManager.definitions 里
· 每个 state_toggle 的 param 必须在 moc3 参数表里
· 每个 state_toggle 的 onValue 必须落在 param 的 range 内
· 每个 fallback 的 group 必须存在
任一违反 ⇒ 非零退出
```

**闸 3：与旧数据对账（迁移期）**
```
l2d_behavior 生成后，与现有 ship_l2d_map.json / motion_chain.json 逐字段比对：
  新增的字段    → 记录（说明旧版漏了）
  消失的字段    → 报错（说明新版丢了数据）
  值不一致      → 报错并列差异
```

### 步骤 3：页面只读 `l2d_behavior`

```
页面加载：
  fetch('l2d_behavior/<model>.json')  ← 只这一个文件

运行时：
  · 建命中区表：从 behaviors[].geometry + moc3 drawable 顶点
  · 建状态表：从 behaviors[].effects 里 kind==="state_toggle" 的项
  · 建动作表：从 motions[].endState 直接得到跨动作保留值
  · 不再需要：ensureStateToggles / loadActionMap / _truthStateFor / _initOvHold 的启发式
```

**页面的启发式全部删掉**：
```
删除：_flagOn 的类型判断（type∈{2,7,...} ⇒ true）—— 数据里直接给
删除：_needRepeat 的三个条件拼接 —— 数据里直接给
删除：_truthStateFor 的 state_sets 键语义推断 —— 数据里直接给 endState
删除：stateParams 的白名单过滤 —— 数据里直接给 stateParams
```

---

## 四、运行时写入模型（保留，但简化）

优先级表保留（它是真源语义的映射，不是启发式）：
```
P_COSTUME=40  P_STATE=30  P_REL=26  P_REVERT=25  P_SMOOTH=20  P_BASE=10
```

**但写入源从 6 处收敛到 3 处**：
```
① 动作曲线（Cubism 自己写，优先级最低）
② 状态开关（从 l2d_behavior 的 state_toggle，走 P_STATE）
③ 拖动/联动（从 l2d_behavior 的 listener/relation，走 P_REL）

删除 _initOvHold（它的职责被 ② 覆盖）
删除 stateApply 里 STOGS 的 _flagOn/_needRepeat 推断
```

---

## 五、验收方式：从「目视」到「自动回归」

### 5.1 离线回归（不需要用户）

```python
scripts/diag/regress_l2d_behavior.py
  对每个模型：
    ① 加载 l2d_behavior
    ② 对每个有 effects 的区，模拟点击（真实 pointer 事件）
    ③ 读 core 参数实际值
    ④ 与 behaviors[].effects 的期望值比对
    ⑤ 输出 PASS/FAIL 矩阵
```

**这是从「用户说点了没反应」到「CI 自动发现」的关键。**

### 5.2 覆盖矩阵

```
模型数 × 区数 × effect 数 = 总断言数
例：238 个 Live2D 模型 × 平均 40 个区 × 平均 1.3 个 effect ≈ 12376 个断言
每轮全跑约 3-5 分钟（CDP 批量）
```

---

## 六、迁移路径（不破坏现有功能）

```
阶段 A（1 轮）：写 build_l2d_behavior.py + validate（闸 1/2），生成数据但不接页面
             ⇒ 目的：先看「真源到底有多少条没被还原」
阶段 B（1-2 轮）：页面双读（l2d_behavior 优先，旧数据兜底），跑离线回归对比两套结果
             ⇒ 目的：证零回归
阶段 C（1 轮）：页面只读 l2d_behavior，删除启发式
             ⇒ 目的：收敛
阶段 D（持续）：每加一个模型/一次游戏更新，只跑 build + validate + regress
```

**每阶段都有可回退点**（旧数据保留，页面读哪份由开关控制）。

---

## 七、这个方案为什么能「一劳永逸」

| 局限（现状） | 方案如何解决 |
|---|---|
| 数据散在 6 个文件，跨文件对照才能判断 | 1 个文件，按区聚合 |
| 字段名不一致（idle/fallback_idle/_idleVariantNo） | 生成时统一，且带 source 追溯 |
| 缺字段静默失效 | 闸 1 覆盖完整性：遗漏即报错 |
| 语义错误靠目视发现 | 闸 2 语义自洽 + 离线回归 |
| 改一处坏一处 | 数据是生成物，改生成器一次全模型生效 |
| 新模型接入重新踩坑 | 生成器 + 闸门是通用的 |
| 用户验收成本高 | 自动回归代替目视 |

**核心转变：从「改代码适配数据」变成「改生成规则适配真源」。**
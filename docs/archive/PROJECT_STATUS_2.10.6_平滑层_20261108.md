<!-- 2.10.6 平滑层（阶段1 两项缺口的同一根因）| 原第 182-242 行 | 2026-11-08 外迁 -->

#### 2.10.6 平滑层（阶段1 两项缺口的同一根因）：机制已就绪（2026-11-08）

**为什么需要它**
```
阶段1 的 1.2（快照语义对齐 RefreshParameterStore）与 1.4（门读 target 不读 core）
两项"部分完成"的**同一根因**：paramExec 只有「每帧覆盖渲染值」一层，
缺真源的「三值 + per-drag 平滑」：
  parameterStartValue（起点）/ parameterTargetValue（目标）/ parameterValue（渲染值）
  + 每帧按 `smooth` 推进
```

**算法（真源 `live2dextend.lua:156-164` 逐字，**不是**"每帧逼近"）**
```lua
slot3 = min(max((slot3 or 0) + (slot4 or Time.deltaTime), 0), slot2)
return slot0 + (slot1 - slot0) * slot3 / slot2, slot3
```
⇒ **固定起点 + 累计时间线性插值** ⇒ T 时刻精确到达、与帧率无关

**三步落地（风险逐级释放）**

| 步骤 | 内容 | 验证 |
|---|---|---|
| 第1步 | 影子计算（只算不生效） | WF-16 仍 **19/19 全绿** ⇒ **零影响** |
| 第2步 | 算法独立验收（纯函数，9 条判据） | **全部通过**（含帧率无关 Δ=0、交叉复算 mismatch=0） |
| 第3步 | `apply` 开关（与影子共用同一份 `_sv`） | 端到端 `applied:{Stock2:4}` / `pinSkip:{}` / 页面健康 |

**默认状态**：`__l2SmoothCfg={on:false, apply:false}` ⇒ **产品行为完全不变**

**三项数据核查（其中一项否定了我原方案）**

| 项 | 结果 |
|---|---|
| `smooth` 单位 | **毫秒**（中位数 100，出现 2222 次） |
| 同一参数多行不同 smooth | **48 个**（`touch_drag1` 有 12 个值 10~3000）⇒ **必须按行配置，不能按参数** |
| `relation_parameter` 非空 | **52 行** ⇒ 需要第二套算法（`Mathf.SmoothDamp`） |

**启用条件（三条，全满足才启用）**
```
① 数据：smooth/revert_smooth 覆盖率 100%  ⇒ **已满足**
② 独立验收路径：verify_smooth_algo.py（9 条）+ verify_smooth_min.py  ⇒ **已满足**
③ 按**行**启用（不是按参数）—— 待实现（因 48 个参数有多值）
```

**已知未做（记为后续）**
```
· 第二套算法 Mathf.SmoothDamp（relation_parameter 52 行）
· 回弹路径用 `smoothRevert`（本步只实现了推进用 `smooth`）
· 按行白名单（当前白名单键是 param，而真源按行配置）
· 把平滑层接到 `listener_data.change` 通道（见 2.10.5，需 60 行逐行验证）
```

**环境限制（必须记录，否则后人白费力气）**
```
① headless 帧间隔实测 **~285~313ms**（rAF ~3.2Hz），而 smooth 中位数 **100ms**
   ⇒ 帧间隔 > 平滑时长 ⇒ 采不到中间值
   ⇒ 必须用测试专用出口 `__l2SmoothDurOverride` 把时效拉长到 1500ms
② 高频 put 会与产品每帧自己的 put **竞态** ⇒ target 反复重置
⇒ 判据：验算法用纯函数；验集成不能靠高频外部驱动
```



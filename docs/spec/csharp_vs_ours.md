# C# (Live2dCharWrap) 接口 vs 我们的实现

判据：人工声明对应物 + 必须能在 `gallery_src/index.html` grep 到证据行号。
声明为 have/partial 但 grep 不到 ⇒ 自动降级为 **none-evidence-missing**。

| C# 接口 | 我们的对应物 | 证据行 | 状态 |
|---|---|---|---|
| `SetParameterValue` | paramExec + commit 的唯一写入 | L7715 | **have** |
| `AddParameterValue` | **没有真正实现** —— commit 里故意不执行 Additive/Multiply | L7699 | **partial** |
| `ChangeParameterData` | **没有** —— 真源每帧批量改参数数据，我们是逐参数 put | L7859 | **partial** |
| `SetParaRange` | **没有** —— 我们不做参数值域设置（core 自己有 min/max） | — | **none** |
| `RefreshParameterStore` | _wdvSkipIdx + _saveParamsHook（手搓，非官方组件） | L2599 | **partial** |
| `GetTouchPart` | __l2GetTouchPart（已实现，arr=TouchSpecial/Head/Body） | L6696 | **have** |
| `SetTouchParts` | 硬编码三部位（真源读 assistantinfo.assistantTouchParts） | L6707 | **have** |
| `GetDragPart / SetDragParts` | hitAreas 补全 TouchDrag*（已实现） | L4821 | **have** |
| `GetDrawablePart` | geomOf / _partIds 相关 | L4816 | **partial** |
| `SetCenterPart` | **没有** —— 分屏线的中心部件切换 | — | **none** |
| `SetAction` | play() → mm.startMotion | L3567 | **have** |
| `SetReactMotions` | **未核实**（可能是 idleActions 那套） | — | **unknown** |
| `IgonreReactPos` | _l2dIgnoreReact / lockReact | L3191 | **partial** |
| `FixedReactRange` | **没有** | — | **none** |
| `SetMouseInputActions` | pointerdown/up 事件（我们自己挂的） | L866 | **have** |
| `get_Additive / get_BlendAdditive` | MODE_TO_BLEND + BLEND_ADDITIVE 常量（只是标签） | L2755 | **partial** |
| `get_DefaultValue / get_MaximumValue / get_MinimumValue` | core.getParameterDefaultValue 等 | L5572 | **have** |

## 统计
- have: 7
- partial: 6
- none: 3
- unknown: 1

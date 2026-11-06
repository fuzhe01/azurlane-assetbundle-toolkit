# Live2dCharWrap 暴露的接口（第 2 层正式边界）

来源: `files/il2cpp/global-metadata.dat`（ToLua 生成的 Wrap 注册表）

## 参数写入/模式（最关键） (9)
- AddParameterValue
- ChangeParameterData
- SetParaRange
- SetParameterValue
- get_Additive
- get_BlendAdditive
- get_DefaultValue
- get_MaximumValue
- get_MinimumValue

## 官方快照（CubismParameterStore） (1)
- RefreshParameterStore

## 触摸/部位 (6)
- GetDragPart
- GetDrawablePart
- GetTouchPart
- SetCenterPart
- SetDragParts
- SetTouchParts

## 动作/播放 (4)
- SetAction
- SetReactMotions
- get_FinishAction
- set_FinishAction

## 反应/视线 (11)
- FixedReactRange
- HeadAimIK
- IgonreReactPos
- SetReactMotions
- _CreateFixedDefine
- get_AimOffset
- get_AimTarget
- get_reactPos
- set_AimOffset
- set_AimTarget
- set_reactPos

## 拖拽/输入 (12)
- SetMouseInputActions
- SetRate
- get_DragCheckRate
- get_DragRateX
- get_DragRateY
- get_blurRotateDelta
- get_mouseVector
- set_DragCheckRate
- set_DragRateX
- set_DragRateY
- set_blurRotateDelta
- set_mouseVector

## 疑似缺口
- AddParameterValue
- ChangeParameterData
- SetParaRange
- SetParameterValue
- get_Additive
- get_BlendAdditive
- get_DefaultValue
- get_MaximumValue
- get_MinimumValue
- RefreshParameterStore

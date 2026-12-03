# 交互提示光球：真源位置算法完全破译（2026-12-03）

> 用户指出三个问题：① 光球位置/图标不对，应该有一份映射表说明每个光球的位置和图标；
> ② 游戏中光球位置随呼吸动作轻微移动；③ 控制条开关不如游戏放大镜 UI 开关，想复刻。
> 本轮只读真源，先把算法定死，再动手。

## 一、真源位置算法（view/ship/l2dboundsui.lua:63-105）

```lua
step():
  slot1 = UICamera
  slot2 = ScreenToWorldPoint(0,0)        -- 屏幕左下世界坐标
  slot3 = ScreenToWorldPoint(W,H)        -- 屏幕右上世界坐标

  for each bound (MeshRenderer):
    slot12 = bound.bounds.min            -- 世界包围盒最小
    slot13 = bound.bounds.max            -- 世界包围盒最大

    -- 可见性
    if not visible: hide
    elseif isPlaying and not MatchPlayingList(name): hide   -- anim_white_list
    elseif not isPlaying and MatchIdleBlackList(name): hide -- idle_black_list
    elseif 包围盒与屏幕完全不相交: hide

    -- ★ 位置（关键）
    slot15 = clamp(bounds.min, 屏幕左下)  -- 包围盒裁剪到屏幕
    slot16 = clamp(bounds.max, 屏幕右上)
    slot17 = slot16.x - slot15.x         -- 裁剪后宽
    slot18 = slot16.y - slot15.y         -- 裁剪后高
    UI.position = Vector3(slot15.x + slot17/2, slot15.y + slot18/2)
    UI.sizeDelta = Vector2(slot17*scaleX - 10, slot18*scaleY - 10)
```

**结论**：
1. 光球位置 = **drawable 的世界包围盒中心**（不是顶点质心！）
2. 包围盒裁剪到屏幕后取中点 ⇒ 出屏的区被裁到屏幕边缘（这解释了历史提交里"钳到边缘"的说法来源）
3. `bounds` 来自 `MeshRenderer.bounds`，每帧从**形变后的顶点**算 ⇒ **随呼吸/动作轻微移动**（用户观察正确）
4. `sizeDelta` = 包围盒尺寸 × 屏幕缩放 - 10 ⇒ 光球大小也随包围盒变

## 二、我们当前实现与真源的差距

| 项 | 真源 | 我们当前 | 差距 |
|---|---|---|---|
| 位置 | MeshRenderer 包围盒**中心** | drawable 顶点**质心** | ❌ 根本不同（凹形 mesh 差很大） |
| 每帧重算 | bounds 随形变变 ⇒ 随呼吸移动 | 顶点质心也每帧算，但质心对呼吸不敏感 | ⚠️ 视觉上"不动" |
| 大小 | sizeDelta=包围盒尺寸×缩放-10 | 固定 CSS 大小 | ❌ 大小不对 |
| 出屏 | 裁剪到屏幕边缘 | P0 后隐藏（SIREN 语义） | ⚠️ 与真源相反，但与 SIREN 一致 |
| 图标 | prefab 层展开（已对） | 已对 | ✅ |
| 开关 | 放大镜 UI（不是普通 button） | 控制条文字按钮 | ⚠️ 用户要求复刻 |

## 三、两个语义冲突要注意

**真源（游戏主界面）**：出屏区裁剪到屏幕边缘（L97-100 明确 clamp）
**SIREN（查看器）**：hints/index.js:173「出屏区藏点」

这是两个不同产品的语义。我们画廊以 SIREN 为标尺，但光球是游戏特有的功能
（SIREN 根本没有光球层）。所以光球这部分应**以游戏真源为准**（否则就没有复刻意义）。

## 四、放大镜 UI 开关

真源开关 = `Live2dConst.l2d_bound_open` + 主界面放大镜按钮。
需要查按钮的具体 UI 形态（在哪个 prefab、什么图标、点击行为）。
—— 下一步查 `l2dboundsui.lua` 的 toggle 接口和放大镜按钮引用。

## 五、方案（待用户确认后执行）

### 修①：位置改为世界包围盒中心
```
当前: mx = 顶点质心
改为: 遍历 getDrawableVertexPositions → 算 min/max → 中心 = (min+max)/2
      （在模型局部空间算包围盒，再投影；等价于 MeshRenderer.bounds 中心）
```
⚠️ 注意：真源用**世界**包围盒（MeshRenderer.bounds，含模型变换），
   我们的世界变换链 = worldTransform.apply(顶点×ppu)。
   包围盒中心在世界空间算最准：先各自投影 4 顶点，再取 min/max 中点。

### 修②：大小按包围盒尺寸
```
sizeDelta = (bboxW * kx - 10, bboxH * ky - 10)
```

### 修③：随呼吸移动
用修①的每帧重算即可自动获得（包围盒随形变顶点变）。

### 修④：复制放大镜 UI 开关
查真源按钮形态后复刻（下一步）。

### 修⑤：出屏处理
以游戏真源为准：clamp 到屏幕边缘（恢复历史 P0 之前的行为），
但加开关可切到 SIREN 的"藏点"语义。
**这条与用户之前确认的 P0 相反，需用户明确拍板。**

## 六、待确认
1. 修①-③（位置/大小/呼吸）—— 建议做，纯正确性修复
2. 修④（放大镜 UI）—— 用户明确要求，需先查 UI 形态
3. 修⑤（出屏 clamp vs 隐藏）—— **需用户拍板**（与之前 P0 结论冲突）

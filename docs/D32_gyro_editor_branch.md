# D32 陀螺仪分支：真源核实与适用性判定（2026-12-11）

> 真源：`D:\AzurLaneLuaScripts\CN\view\ship\live2ddrag.lua:750-776`
> 数据：`inputs/azdata/ship_l2d.json`

## 一、真源全文（L750-776）

```lua
 751: slot2 = 0
 752:
 753: if slot0.gyroX and not math.isnan(slot1.y) then
 754:     slot2 = Mathf.Clamp(slot1.y * slot0.sensitive, -0.5, 0.5)
 755: elseif slot0.gyroY and not math.isnan(slot1.x) then
 756:     slot2 = Mathf.Clamp(slot1.x * slot0.sensitive, -0.5, 0.5)
 757: elseif slot0.gyroZ and not math.isnan(slot1.z) then
 758:     slot2 = Mathf.Clamp(slot1.z * slot0.sensitive, -0.5, 0.5)
 759: end
 760:
 761: if IsUnityEditor then
 762:     if L2D_USE_RANDOM_ATTI then
 763:         if slot0.randomAttitudeIndex == 0 then
 764:             slot0:setTargetValue((math.random() - 0.5 + 0.5) * (slot0.range[2] - slot0.range[1]) + slot0.range[1])
 765:             slot0.randomAttitudeIndex = L2D_RANDOM_PARAM
 766:         elseif slot0.randomAttitudeIndex > 0 then
 767:             slot0.randomAttitudeIndex = slot0.randomAttitudeIndex - 1
 768:         end
 769:     end
 770: else
 771:     slot0:setTargetValue((slot2 + 0.5) * (slot0.range[2] - slot0.range[1]) + slot0.range[1])
 772: end
 773:
 774: slot0._parameterUpdateFlag = true
 775: end
 776:
```

关键前置（L758）：

```lua
slot1 = Input.gyro and Input.gyro.attitude or Vector3.zero
```

`slot0.sensitive = 4` 是**构造函数硬编码**（L98 `slot0.sensitive = 4`），
**不是**从 `ship_l2d.json` 的 `sensitive` 字段读的。
（数据里那 12 行的 `sensitive` 全是 0，但那是无关字段，不影响真源。）

## 二、D32「随机选」的适用性判定：不需要实现

```
随机分支完整位于 `if IsUnityEditor then` 里。
`IsUnityEditor` 是 C# 运行时注入的全局（lua 全库无定义；
  其它用法如 sharemgr.lua:110 `if not IsUnityEditor and PLATFORM_CODE == PLATFORM_CH`
  语义就是"编辑器 vs 正式包"）。
⇒ 正式发布版走 `else` 分支，**不存在随机选**。

⇒ 网页端实现随机选 = 实现了一个游戏里没有的行为。
   **D32 判定为「不适用」，不是「未实现」。**
```

## 三、但 else（陀螺仪）分支是真缺口 —— 这是本轮的实际发现

页面里 `gyro_x` / `gyro_y` / `gyro_z` 只在**注释**中出现（`index.html:9099`），
**活代码零实现**。

### 数据面

```
有 gyro 的行：12 行 / 6 个皮肤
取值组合：{(gyro_x=1): 6 行, (gyro_y=1): 6 行}   gyro_z 全 0
range 例：[-30,30] / [-10,10]
```

### PC 浏览器上的等价行为

```
`Input.gyro` 在 PC 浏览器里不存在
⇒ slot1 = Vector3.zero
⇒ slot2 = 0
⇒ setTargetValue((0 + 0.5) * (hi - lo) + lo) = **range 的中点**
```

即：**这 12 行在 PC 上应当恒为区间中点**，且不随鼠标变化。

### 页面现状 = 真缺陷

页面没有这条逻辑 ⇒ 这些行的参数停在 `start_value`（多半是 0），
而不是区间中点（例 `[-30,30]` 的中点 0 恰好相同，但 `[-10,10]` 也是 0……
**需要逐行核对中点是否恰为 0**，若中点≠start_value 就是可见差异）。

## 四、结论：两项都不需要实现（已逐行核算）

### 陀螺仪分支的等价性核算

真源在 PC 上的结果 = `(0 + 0.5) * (hi - lo) + lo` = **区间中点**。
逐行算这 12 行：

```
id         skin     gyro     range           start   mid    相同?
202        205131   1/0/0    [-30.0, 30.0]    0.00    0.00   YES
203        205131   0/1/0    [-30.0, 30.0]    0.00    0.00   YES
204        205015   1/0/0    [-30.0, 30.0]    0.00    0.00   YES
205        205015   0/1/0    [-30.0, 30.0]    0.00    0.00   YES
207        405031   1/0/0    [-10.0, 10.0]    0.00    0.00   YES
208        405031   0/1/0    [ -3.5,  3.5]    0.00    0.00   YES
30186306   301863   1/0/0    [ -1.0,  1.0]    0.00    0.00   YES
30186307   301863   0/1/0    [ -1.0,  1.0]    0.00    0.00   YES
3040523    304052   1/0/0    [-15.0, 15.0]    0.00    0.00   YES
3040524    304052   0/1/0    [-15.0, 15.0]    0.00    0.00   YES
4990526    499052   1/0/0    [-10.0, 10.0]    0.00    0.00   YES
4990527    499052   0/1/0    [-10.0, 10.0]    0.00    0.00   YES

中点 != start_value 的行数: 0
```

**12 行的 range 全部对称（±30 / ±10 / ±1 / ±3.5 / ±15），中点恒为 0；
start_value 也恒为 0 ⇒ 逐行相等。**

### ⇒ D32 两项判定

```
① 「随机选」   ：正式版不存在该分支 ⇒ **不适用**，实现它反而引入游戏没有的行为
② 「陀螺仪」   ：PC 上等价结果 = start_value（12 行全部核过）⇒ **零差异，不需要写**
```

**D32 结项：不实现，且这不是"未做"，是"做了也没用"。**

判据脚本：`.diag/_gyromid.py`（一次性核算，结论已入档；如需复算，
读 `inputs/azdata/ship_l2d.json` 取 `gyro_x/y/z` 非零行，
按 `mid = 0.5*(hi-lo)+lo` 与 `start_value` 比对）

## 五、可复用经验

```
真源里出现 `if IsUnityEditor then ... else ... end` 时，
**必须判定哪一支是正式版**，不能默认第一支就是。
本项目已因此差点把"编辑器调试专用"实现成产品功能。
识别方法：grep 该全局在其它 lua 里的用法，看语义（编辑器专用 / 正式包放宽限制）。
```

技能: 无新增（写入本文档）
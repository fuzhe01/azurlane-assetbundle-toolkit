# D32 陀螺仪分支：真源核实与适用性判定（2026-12-11）

> 真源：`D:\AzurLaneLuaScripts\CN\view\ship\live2ddrag.lua:750-776`
> 数据：`inputs/azdata/ship_l2d.json`
>
> 🔴 **2026-12-11 审核后更正：本文正文有两处实质错误，先读文末「审核更正」再看正文。**
> - 最强证据是 `const.lua:350 L2D_USE_RANDOM_ATTI = false`（编译期常量），不是 `IsUnityEditor`
> - **陀螺仪分支早已实现**（`l2d_look.js:71-89`），正文第三节「是真缺口」整段作废
> - 最终结论不变：D32 两项都不需要新增代码，但理由与正文所写不同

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

## 三、❌【已作废，见文末更正二】else（陀螺仪）分支是真缺口 —— 这是本轮的实际发现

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

---

# 🔴 审核更正（audit-d32，VERDICT: PASS）—— 本文档原有两处实质错误

> 审核给了 PASS（结论成立），但指出**依据链不是最强的一条**，且
> **「陀螺仪分支是真缺口」这个判断完全错误**。以下为更正，原文保留供追溯。

## 更正一：最强证据是 `L2D_USE_RANDOM_ATTI = false`，不是 `IsUnityEditor`

原文只用 `IsUnityEditor` 立论，这要求先证明「正式包 `Application.isEditor == false`」——
该命题在纯 lua 静态层面**无法被证伪**，是逻辑薄弱环节。

审核找到更硬的证据（`D:\AzurLaneLuaScripts\CN\const.lua:350-351`）：

```lua
L2D_USE_RANDOM_ATTI = false
L2D_RANDOM_PARAM = 60
```

```
① 这是**编译期常量**，不依赖运行时/构建期判断
② 五语种（CN/EN/JP/KR 在 L350-351，TW 在 L403-404）**全部 false**
③ 全库 40 处命中，**无任何一处把它赋为 true**
⇒ 即使 IsUnityEditor 为 true、即使在编辑器里跑，
   `if L2D_USE_RANDOM_ATTI then` 仍是 false ⇒ **随机体（L762-770）永不执行**
   连 L87 的 `randomAttitudeIndex = L2D_RANDOM_PARAM` 也是死写入。
```

**⇒ 结论不依赖 `IsUnityEditor` 的取值，依据链由此闭合。**

补充：`IsUnityEditor` 的真实来源是 `main.lua:13`：
```lua
IsUnityEditor = UnityEngine.Application.isEditor
```
全库 870 处用法语义全部是「编辑器调试通道」（跳过权限申请 / 键盘快捷键 / 跳过 GC 线程），
可作为**辅助**证据，但不再是主证据。

## 更正二：陀螺仪分支**早已实现**，不是缺口（原文第三节整段错误）

原文写「页面里 `gyro_x`/`gyro_y`/`gyro_z` 只在注释中出现，活代码零实现」——**这是误判**。

**误判原因**：我 grep 的关键词是蛇形 `gyro_x` / `gyro_y` / `gyro_z` / `sensitive`，
而页面用**驼峰 + 别的命名**，一次没命中就断定"零实现"。

**实际实现（审核给出，已复核）**：

```
gallery_src/l2d_look.js:71-89        _gyroValsNow()
gallery_src/l2d_look.js:84-85        const mid=(rg[0]+rg[1])/2, half=(rg[1]-rg[0])/2;
                                     out[it.param] = mid + n * half;
gallery_src/index.html:9296-9315     LOW 优先级 ticker（伪造源）
gallery_src/index.html:15937-15939   paramExec.put(k, gv[k], 14)   // P_GYRO=14
```

**公式等价性**（审核实测，`n = slot2 × 2`）：

```
真源  (slot2 + 0.5) * (r1 - r0) + r0
页面  mid + n * half  =  (r0+r1)/2 + 2*slot2*(r1-r0)/2  =  (r0+r1)/2 + slot2*(r1-r0)
两者代数恒等；实测差 ≤ 5.5e-17（浮点噪声）
```

四个参数逐一核对（BGX / ParamBGMoveX / touchX / beijingY）diff 分别为 0 / 5.5e-17 / 0 / 0。

**数据面**（审核核对 `Output/gallery_v2/l2d_runtime_meta.json`）：
6 个模型 / 14 条，range 与真源逐条一致。

⚠️ 审核还提醒一个**工具陷阱**：用 PowerShell `ConvertFrom-Json` 读该 meta 会因
大小写重复键（`ParamZZY` / `Paramzzy`）报错并返回 **"0 个模型"的假结果**，
必须改用 `JSON.parse`（node）才得到 6。**这类假结果会直接导致"无数据可跑"的错误结论。**

## 更正三：`gyro_z` 恒 0，`elseif` 链在本数据集上与页面等价

```
gyro_x 非零：6 行    gyro_y 非零：6 行    gyro_z 非零：0 行
同行双真（gyro_x 与 gyro_y 同时为 1）：0 行
⇒ 真源的 elseif 链与页面的「每条独立判定」在本数据上行为完全一致
```

## 更正后的 D32 最终结论

```
① 「随机选」：**不适用**。依据 = L2D_USE_RANDOM_ATTI=false（编译期常量，五语种一致，全库无赋值）
② 「陀螺仪」：**早已实现**（l2d_look.js:71-89），公式代数恒等，6 模型/14 条数据齐全
⇒ D32 两项都不需要新增代码，但**理由完全不同**：
   ① 是"游戏里没有这个行为"
   ② 是"已经有了，我之前没搜到"
```

## 附：两处审核指出的非阻塞偏差（不属 D32，另行记录）

```
1. BGX / BGY 被过度驱动
   真源 id=104/105（skin 205015）的 gyro 三轴全 0 ⇒ slot2 恒 0
   ⇒ 目标值是静止的 0.5。而页面 meta 标为 axis='XY' 随指针动 ⇒ "多动"，非缺失。
2. Input.gyro.enabled 早退未模拟
   真源 L742-748：无陀螺仪时 setTargetValue(0) 并 return（写绝对值 0，**不是**中点）。
   页面无此门，始终写伪造值。
   两条都是 9098-9109 行注释里**已声明的有意偏离**，属设计选择。
```

## 本轮最重要的一条教训

```
「grep 不到」≠「没有实现」。
必须同时搜：命名风格的变体（蛇形/驼峰/Kebab）、语义近义词、
以及「实现是否存在但用了别的抽象层次」。
本次就是只搜了 snake_case 字段名，漏掉了 camelCase 的 _gyroValsNow。
正确做法：断定"零实现"前，至少再搜一次核心概念词（gyro）而不是只有数据字段名。
```

技能: 无新增（该教训写入本文档；若第三次复现再上升为技能）
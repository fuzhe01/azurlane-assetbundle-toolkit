# 真源落实路径与全局性/单模型性判定（2026-11-04）

> 回答用户两个问题：
> ① 「有没有办法**直接落实真源**或者说游戏里的所有设置，而不是这样单独破译？」
> ② 「修的问题哪些是**全局性**、哪些是**单 live2d 模型**？全局性才有拎出来修的价值。」

---

## 第一部分：有办法直接落实真源 —— 用「真源类矩阵」而不是逐个破译

### 方法的由来

过去一个月修了 30+ 个 bug，全部是「用户报 → 挖根因 → 修 → 再报」的循环。
问题不在于耐心，在于**我们不知道真源里到底有什么**——只有出事了才去找。

反过来做：**先把「源包里所有组件类 × 所有模型」扫成一张表**，
再与「产物里落了什么」做差集。**任何遗漏都会自动暴露，不需要等 bug。**

### 已建成的工具链（3 步，可复用）

```powershell
# ① 全库真源类矩阵（264 模型 × 29 类，约 10 分钟）
py -3 scripts/diag/truth_class_matrix.py

# ② 真源 → 产物 差集表（哪类已落、哪类没落）
py -3 scripts/diag/truth_product_diff.py

# ③ 未提取类「是否真有载荷数据」验证（三对照，防把实例数当数据）
py -3 scripts/diag/truth_missing_dump3.py
```

### 这一步已经直接抓出的问题

#### A. 闸门判据错了一条（全局性）

`M01.a`「每个产物模型都有 look 参数」判 `ailunsamuna_3` FAIL，看起来很合理。
但按「单模型问题必是真源端问题」去查，真相是：

```
ailunsamuna_3 源包：CubismLookParameter = 0
                兄弟类 CubismLookController = 0
                moc3 依赖参数 ParamAngleX/ParamAngleY/ParamBodyAngleX/ParamEyeBallX = 全部不存在
```

⇒ **这个模型在资产里确实没有跟随功能**（连被跟随的参数都没有）。
⇒ **闸门的判据本身写错了**：它按「所有模型都必须有」写死，
   而真源是「263/264 有，1 个本来就没有」。

**正确判据应是**：`有 look 的模型数 == 源包里 CubismLookParameter 覆盖的模型数`。
这条对全库适用，不是给 ailunsamuna_3 打一个特例补丁。

#### B. 10 个「有实例但从未提取」的类，逐类验真后只有 **2 个**是真工作

用 `truth_missing_dump3.py`（**三对照全部通过**）逐个验真：

| 类 | 覆盖 | 判定 | 关键证据 |
|---|---|---|---|
| `CubismEyeBlinkController` | 39/264 | **HAS_DATA** | `BlendMode=2` / `EyeOpening=1.0`（跨实例全同 ⇒ 是常量，可写死） |
| `CubismMaskTexture` | 12/264 | **HAS_DATA** | `_size=2048` / `_subdivisions=2~3` / `_renderTextureCount=2~3`（**逐模型变化**） |
| `CubismMaskController` | 259/264 | **GAP_ASSET** | 只有 `_maskTexture` 一个 PPtr，**path_id=0** |
| `CubismExpressionController` | 156/264 | **GAP_ASSET** | `ExpressionsList` PPtr，**path_id=0** |
| `CubismFadeController` | 156/264 | **GAP_ASSET** | `CubismFadeMotionList` PPtr，**path_id=0** |
| `CubismParameterStore` | 156/264 | CONSTANT | 无载荷字段（纯标记） |
| `CubismPoseController` | 156/264 | CONSTANT | 只有 `defaultPoseIndex=0` |
| `CubismMouthParameter` | 155/264 | CONSTANT | 无载荷字段（真名在 GameObject 上） |
| `CubismDisplayInfoCombinedParameterInfo` | 51/264 | CONSTANT | 无载荷字段 |
| `CubismEyeBlinkParameter` | 39/264 | CONSTANT | 无载荷字段 |

**三对照（决定上表可信度）**
| 对照 | 类 | 期望 | 实际 |
|---|---|---|---|
| 阴性 | `CubismPartColorsEditor`（已知无数据） | CONSTANT / PTR_ONLY | ✅ PTR_ONLY |
| 阳性 1 | `CubismLookParameter`（已知有数据） | HAS_DATA | ✅ `Axis`/`Factor=1/10/30` |
| 阳性 2 | `CubismMaskTexture` | HAS_DATA | ✅ `_subdivisions=2~3` |

**⇒ 结论：29 个组件类里，真源提取侧只剩 2 项真工作**（不是 10 项）。

### 那三个 PTR_ONLY 类的载荷到底在哪？（已查到底）

`truth_pptr_resolve.py` + `truth_object_census.py` 双重确认：

```
baerdimo_5 总对象 3384 个：
  有 CubismExpressionController / FadeController / MaskController / PoseController
  但**没有任何 *List 或 ScriptableObject 载荷对象**
  TextAsset 只有 1 个（= physics3，已导出）
  ExpressionsList PPtr = {m_FileID:0, m_PathID:0}   ← 空引用
```

两种独立读法对照一致（`read_typetree()` 与 `read()` 取属性都得同一个 PPtr）⇒ **结论可靠**。

⇒ **游戏资产里这三类功能的数据是空的**，运行时由游戏代码从别处加载
（最可能是服务端下发或另外的 AssetBundle，不在我们已下的资产里）。

**⇒ 结论：这不是「我们漏提取」，而是「资产本身没有」。**
   ⇒ 表情 / 淡入淡出 / 遮罩在 web 端无法真源还原，记已知缺口，闸门放行。

### 对比：哪些是「资产本身没有」vs「我们没提取」

| 情形 | 例子 | 处置 |
|---|---|---|
| 资产有数据、我们没提取 | `CubismMaskTexture`(12 模型) | ★ 可补 |
| 资产有常量、我们没落 | `CubismEyeBlinkController`(39 模型, BlendMode=2) | ★ 可补（写死） |
| 资产有实例、无载荷 | 三个 PTR_ONLY 类 | 记缺口，闸门放行 |
| 资产有实例、全默认值 | `CubismPartColorsEditor` | 已否证，不补 |

---

## 第二部分：全局性 vs 单模型性 —— 之前修的 30+ 个问题怎么分

### 判定标准（三条，机械可判）

| 级别 | 判据 | 价值 |
|---|---|---|
| **全局性** | 逻辑是「遍历全库 + 通用判据」，无模型名/参数名硬编码 | **高**，一次修全库受益 |
| **单模型性** | 引用了具体模型名或具体参数名 | 低；多半是真源缺口的补丁 |
| **伪单模型** | 看似只影响一个模型，但根因是全局判据写错 | **最高**，修判据全库受益 |

### 实测：产品代码里的硬编码只有 6 处（`globality_audit.py`）

```
gallery_src/index.html  6 处，全在 ougen_8
  L1429 'ougen_8': [...]          ← COSTUME_LINK 配置表
  L1432 'aersasi_2': [...]        ← 同上
  L1694 'ougen_8': {ShoseOff: ['Param352']}   ← 真源依据（§193 实测）
  L1748 'ougen_8': [{Param373...}]            ← 真源依据（§174 实测）
```

**这是好结果**：653 处硬编码模型名里，**只有 6 处在产品代码**，
其余 647 处全在 `scripts/diag/` 的**一次性探针**里（探针本就该指定模型，不算债）。

### 逐条判定（之前 30+ 个修复）

#### 全局性问题（已在产品层修复，全库受益）

| § | 问题 | 为什么是全局 |
|---|---|---|
| §182/§205 | HitAreas 用 moc3 字符串猜 | 改为源包 `CubismRaycastable`，264 模型全对齐 |
| §191 | 动作播放时丝袜消失 | `CONST_SKIP_PARAMS` 改**动态判据**（`interactive_params_for(model)`），无硬编码 |
| §203 | 待机变体切换残留 | `_writeDefaults` 用 `paramSets[group]` + 离线曲线集，无模型特判 |
| §188/§189 | 三层跟随只做了眼球 | 改为读 `CubismLookParameter`，263 模型自动生效 |
| §187 | 三层跟随完全不生效 | `cm` 是局部变量，每帧从 `im.coreModel` 现取——**框架级 bug** |
| §195 | 三层跟随看不到 | 时序问题（UTILITY 优先级），全库通用 |
| §201 | 鼠标移出闪回 | 对齐触屏语义（保持），全库通用 |
| §177 | 15 个「沉默型」缺陷 | 局部 import / 未初始化变量 / 无 main 保护，全库通用 |
| §206 | 服务器硬编码旧副本路径 | 改走 `paths.py`，全库路径可移植 |
| §209 | index.js 缓存致 261 模型不可见 | 加版本戳 + 运行时校验，全库通用 |
| **本轮** | **闸门 M01.a 判据写错** | 应改为「与源包覆盖对齐」，而非「必须全有」 |

#### 单模型性问题（8 个，全部集中在 `ougen_8`）

| § | 问题 | 为什么是单模型 | 真源状态 |
|---|---|---|---|
| §163 | 少一只鞋 | 只查 `ougen_8` | ❌ 后来被 §193 推翻 |
| §192 | 双脚鞋联动 | `ShoseOff` 单参数 | ✅ 真源里本来就是联动的 |
| §193 | `Param352` 是第二只鞋开关 | 逐参数穷举 582 个所得 | ✅ 有真源依据（穷举) |
| §199 | 初始 pin 联动参数 | 同上 | ✅ 配置表，非补丁 |
| §200 | `Param500` 隐藏全丝袜 | 逐 drawable 穷举 | ✅ 有真源依据 |
| §174 | `Param373` 是分屏线驱动 | 逐参数穷举 | ✅ 有真源依据 |
| §202 | 手掌消失 `Param163` | 逐参数穷举 | ⚠️ 待确认游戏行为 |
| T3 | `idle9` 臀部特写 | `ougen_8` 特有问题 | ✅ 真源（曲线覆盖矩阵） |

**关键观察：这 8 个「单模型」问题，6 个的解决方式是「穷举该模型的全部参数/drawable」**，
而不是「从真源表里读到配置」。

⇒ **按用户判据，这正是真源端不够落实的症状**：
如果 `ship_l2d.json` 已经完整表达了「哪个区驱动哪些参数、哪些参数联动」，
这些就不需要逐模型穷举。

### 单模型问题的真源根因（这条最有价值）

查 `ship_l2d.json` 对模型的覆盖率（按权威脚本 `build_ship_l2d_map.py` 的 `painting` 映射）：

```
ship_l2d.json        2506 行
可映射到 painting    111 个 unique 模型名
其中有实际 l2d 资产  106 个
实际模型总数         264
⇒ 覆盖率 106/264 = **40.2%**
⇒ 未覆盖 158 个模型
（另有 5 个 painting 在配置里但资产包不存在）
```

⇒ **这才是「单模型问题」的真正源头**：
`ship_l2d.json` 只覆盖 **40.2%** 的模型，剩下 158 个没有任何真源配置，
只能靠逐模型穷举。

而 `ougen_8` 恰好是**有配置**的那个 —— 所以它的历史问题最多，
因为只有它做过大量真源对照实验（有配置才对照得起来）。

⚠️ 本轮先算成「111/264」是错的：我一开始拿 `skin_template` 的 `id` 字段去对，
但权威映射是 **`painting`** 字段。改正后是 106/264。
这提醒：**任何覆盖率数字必须用项目里的权威脚本口径，不能自己现写映射**。

### 结论：该拎出来修的是哪几类

**已确认的真源提取侧摊账（29 个组件类）**

| 档 | 数量 | 类 |
|---|---|---|
| DONE 已落实 | 13 | Live2dChar / LookParameter / DisplayInfo*Param / DisplayInfo*Part / Raycastable / Moc / PhysicsController / Model / Parameter / Part / Drawable / CriSrcMouthInput / MouthController |
| **★ HAS_DATA 可提取** | **2** | `CubismEyeBlinkController`（39 模型，常量） / `CubismMaskTexture`（12 模型，逐模型变化） |
| GAP_ASSET 资产无载荷 | 3 | MaskController / ExpressionController / FadeController（PPtr 全空引用） |
| CONSTANT 无需提取 | 6 | PartColorsEditor / ParameterStore / PoseController / MouthParameter / CombinedParameterInfo / EyeBlinkParameter |
| RUNTIME_ONLY 资产无 | 5 | Renderer / RenderController / Raycaster / PartsInspector / ParametersInspector |

⇒ **真源提取侧只剩 2 项真工作，其余全部有结论。**

| 优先级 | 事项 | 理由 |
|---|---|---|
| ✅ **已完成** | 闸门 M01.a 判据改为「与源包覆盖对齐」 | 伪单模型问题；闸门 11PASS/2FAIL → **12PASS/1FAIL** |
| **P1** | 提取 `CubismMaskTexture`（12 模型，逐模型变化） | 资产有数据，遮罩尺寸影响渲染完整性 |
| **P1** | 落 `CubismEyeBlinkController`（39 模型，常量 `BlendMode=2`） | 常量，写死即可，可让眨眼与游戏对齐 |
| ✅ **已完成** | 三个 PTR_ONLY 类确认为「资产无载荷」 | 消除「是不是漏了」的反复怀疑 |
| **P2** | `ship_l2d.json` 只覆盖 106/264（40.2%）—— 这决定逐模型穷举是否不可避免 | 158 个模型无任何真源配置 |

---

## 第三部分：方法学沉淀

### 「单模型问题 = 真源端问题」这条判据怎么用

用户的判据完全正确，但**"真源端"不等于"我们漏提取"**，有四种真源端：

1. **提取脚本漏了** → 查源包有没有该组件（有 ⇒ 提取 bug）
2. **资产本身没有** → 查 PPtr 是否空引用 / 组件是否 0 实例（空 ⇒ 记缺口）
3. **配置表没覆盖该模型** → 查 `ship_l2d.json` 的 skin_id 覆盖率（未覆盖 ⇒ 需扩表）
4. **判据写死成"必须全有"** → 查闸门断言是否与真源覆盖率对齐（不对齐 ⇒ 改判据）

**这四种的处置完全不同，必须分清，否则会"修一个坏一个"。**

### 防自欺的一个具体教训（本轮实际发生）

`truth_missing_dump.py` v1/v2 **连续两次阴性对照失败**：

```
v1 把 CubismPartColorsEditor（已知无数据）判成 HAS_DATA
   原因：把 PPtr 列表 _childDrawableRenderers 的"变化"当成载荷变化
v2 仍失败
   原因：空数组 [] 被当成载荷；{r:1,g:1,b:1,a:1}(白) 与 {r:0,g:0,b:0,a:0}(透明) 被当成"变化"
v3 通过
   修法：先按**字段级**归类（PTR/COLOR/SCALAR），PTR 一律不算载荷，
         颜色只认非灰度；空数组归 PTR
```

⇒ **只要结论是"某类有数据"，就必须跑阴性对照**（拿一个已知无数据的类去验）。
不跑就会把"数了实例"当成"挖到真源"，然后写进文档误导下一轮。

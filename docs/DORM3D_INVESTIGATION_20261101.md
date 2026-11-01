# 3D 宿舍（dorm3d）解包与还原调研（2026-11-01）

> 一次性专题调研记录。目的：搞清「3D 宿舍能不能解包、能不能本地浏览、能不能还原互动」，
> 以及每层数据到底在手上还是缺。
>
> **结论先行**：数据层 7/8 拿到，**缺的只有 IK 求解的实现**；100% 还原只有「进游戏」一条路。
> 下次接手从 §9 进。

---

## 1. 结论速览

| 问题 | 答案 |
|---|---|
| 能解包吗 | ✅ 源包 `AssetBundles/dorm3d` 6203 文件 / 3.47 GB，含完整 3D 场景与角色 |
| 三流体量 | `dorm3d` 6203 文件 / 3.47 GB + `island` 7747 文件 / 1.80 GB |
| 能本地浏览吗 | ✅ 单件家具 AssetStudio 直接看；房间可导 FBX 漫游 |
| 能还原互动吗 | ⚠️ 规则全有，**IK 求解要自己实现** |
| 100% 还原 | ❌ 除「进游戏」外无 100% 方案，详见 §7 |

**覆盖角色只有 6 个**（白名单功能，不是全角色）：天狼星 20220 / 能代 30221 / 安克雷奇 19903 /
新泽西 10517 / 大凤 30707 / 埃吉尔 49905。另有房间 4 沙滩、房间 5 浴室、房间 16 咖啡馆是纯场景。

## 2. 源包结构（`files/AssetBundles/dorm3d/`）

```
dorm3d/
├── character/    10 个角色目录（aijier_db、tianlangxing_db…）
│                 tianlangxing_db/res/common 单包 292.6 MB
│                 121,195 对象：GameObject 60294 / Transform 60294 /
│                 AnimationClip 572 / Mesh 12 / SkinnedMeshRenderer 12
├── scenesres/
│   ├── scenes/   29 个场景包，14 个 >300KB
│   │             map_yuanchou_01_scene 16.48 MB（Transform 1947 / Light 77 /
│   │             ReflectionProbe 4 / Terrain 2 / ParticleSystem 210 / LODGroup 246）
│   └── res/all_db_props/basepoly/  432 个家具包（beach/bathroom/carwash/
│                 aijierhostel/anchoragehostel…）
├── effect/       111 张贴图 + prefab/mesh/material/animation
└── furniture/    item / prefabs / res
```

**关键：`Transform` 位置数据可直接读出**（实测 `(-53.537, -3.292, 32.349)`），
说明场景是完整打包的，不是运行时拼装。

## 3. 数据从哪来（三个仓库，都已本地落地）

| 仓库 | 内容 | 体积 | 本地位置 |
|---|---|---|---|
| `AzurLaneTools/AzurLaneData` | **配置表 JSON** | CN 624 文件 / 427 MB | `D:\AzurLaneData\CN` |
| `AzurLaneTools/AzurLaneLuaScripts` | **Lua 反编译源码** | CN 47,276 文件 | `D:\AzurLaneLuaScripts`（按需 sparse） |
| 本仓库 `files/AssetBundles` | **美术资产** | dorm3d 3.47 GB | `D:\备份\files`（junction 到 `files/`） |

### 3.1 LuaScripts 的获取方式（重要）

**不是原始源码，是 LuaJIT 字节码的反编译产物**——特征是满屏 `slot0/slot1` 变量名
（实测 17 个文件里出现 723 次）。链路为：

```
加密的 .lua → 解密（密钥在客户端逻辑）→ LuaJIT 2.1.0 beta3 字节码 → 反编译 → slotN 风格源码
```

**已自动化**（`.github/workflows/update.yml` 每小时跑，五服并行），
所以它是现役、可长期依赖的。

### 3.2 按需拉取（别整份拉）

整份 CN 有 47,276 文件，**不宜全量 clone**。只取需要的模块：

```bash
git clone --depth 1 --filter=blob:none --sparse https://github.com/AzurLaneTools/AzurLaneLuaScripts.git
cd AzurLaneLuaScripts
git sparse-checkout set --cone
git sparse-checkout add "CN/view/dorm3d"        # 渲染层 151 文件 / 1.6 MB
git sparse-checkout add "CN/controller/command/apartment"   # 协议层 17 文件
```

⚠️ 坑：`git sparse-checkout add --no-cone` 子文件路径要加前导 `/`，否则报警告且不生效；
并发 git 进程会留 `.git/index.lock` / `sparse-checkout.lock`，要先停进程再删锁。

### 3.3 配置表完整度

`dorm3d*.json` 共 58 张，**56 张可用**。2 张为 `__ERROR`
（`dorm3d_touch_trigger` 0.8 KB、`dorm3d_ik_timeline_controller` 0.9 KB）——
原因是**游戏后来删了这两个 Lua 模块**（`module 'sharecfg.xxx' not found`），
不是数据损坏，且都是可选边角。

核心表：

| 表 | 大小 | 内容 |
|---|---|---|
| `dorm3d_ik` | 741.8 KB | 651 条 IK 动作定义 |
| `dorm3d_ik_status` | 546.8 KB | 377 条 IK 状态（含 cloth_colliders / camera_group） |
| `dorm3d_dialogue_group` | 319.3 KB | 811 条对话剧本 |
| `furniture_data_template` | 3.26 MB | 全部家具 |
| `dorm3d_camera_anim_template` | 151.6 KB | 相机运镜 |
| `dorm3d_favor` | 29.2 KB | 92 条好感等级 |
| `dorm3d_subtitle` | 20.7 KB | 208 条字幕 |
| `dorm3d_ik_touch` | 7.9 KB | 30 条部位→动作映射 |
| `dorm3d_touch_data` | 19.6 KB | 53 条触摸行为 |

## 4. 资产映射规则（已实测验证 6/6）

配置 → 源包的对应关系，**命名规则已确认**：

| 配置字段 | 例 | → 源包路径 |
|---|---|---|
| `assets_prefix` | `Tianlangxing` | `character/tianlangxing_db/`（**转小写 + `_db`**） |
| `scene_info` 前半 | `map_siriushostel_01` | `scenes/*/map_siriushostel_01_base_scene`（**加 `_base_scene`**） |
| `resource_name` | `Tianlangxing_DB` | 同 `assets_prefix` 规则 |

实测结果：

| 房间 | 名称 | 场景文件 | 角色包 |
|---|---|---|---|
| 1 | 天狼星 | `tianlangxing_db/siriushostel` ✅ | ✅ |
| 2 | 能代 | `nengdai_db/noshirohostel` ✅ | ✅ |
| 3 | 安克雷奇 | `ankeleiqi_db/anchoragehostel` ✅ | ✅ |
| 11 | 新泽西 | `xinzexi_db/newjerseyhostel` ✅ | ✅ |
| 12 | 大凤 | `dafeng_db/dafenghostel` ✅ | ✅ |
| 14 | 埃吉尔 | `aijier_db/aijierhostel` ✅ | ✅ |

## 5. 宿舍系统分层：有什么 / 缺什么

| # | 层面 | 状态 | 位置 |
|---|---|---|---|
| 1 | 配置数据（房间/家具/IK/好感/台词） | ✅ 有 | `AzurLaneData/CN/ShareCfg` |
| 2 | 交互协议（发什么包） | ✅ 有 | `controller/command/apartment/` |
| 3 | 触摸状态机（短按/长按/计数/升级） | ✅ 有 | `view/dorm3d/system/roomtouch/roomtouchsystem.lua`（604 行） |
| 4 | 触发判定（来源+目标+类型 三元组） | ✅ 有 | `roomtouchtriggerrunner.lua`（225 行） |
| 5 | 屏幕→3D 射线命中 | ✅ 有 | `system/roomik/roomikinput.lua`（182 行） |
| 6 | IK 会话调度（防竞态/事件转发） | ✅ 有 | `system/roomik/roomikdriver.lua`（127 行） |
| 7 | IK 状态编排 | ✅ 有 | `system/roomik/roomiksystem.lua`（1156 行 / 68 函数） |
| 8 | **IK 数学求解** | ❌ **缺** | `pg.IKMgr`（C# 侧） |
| — | Unity 渲染/物理/相机 | — | 引擎自带，不用逆向 |

**7/8 拿到源码。**

## 6. 交互链路（读代码得出的完整流程）

```
手指按下 (屏幕坐标)
   ↓ roomikinput.GetIKRaycastTargets
CameraMgr:Raycast(PhysicsRaycaster)         ← Unity 内置射线
   ↓ 命中物体 → 比对 Colliders 列表
source = "body" | "scene_item"；target = "Head"/"Chest"/家具名
   ↓ EmitTouchPress → roomtouchsystem
三元组 (source, target, trigger_type) 唯一确定一条 dorm3d_ik_touch
   ↓ 分流
┌── trigger_type == LONG_PRESS ──┐   ┌── == CLICK ────────────┐
│ 按 hold_time 秒后自动触发        │   │ 抬手时触发              │
│ 有进度圈(仅 hold_time>0.5s)     │   │ 若长按已触发则作废       │
└──────────────────────────────┘   └────────────────────────┘
   ↓ TriggerTouchInfo
   ① 播 action_emote（如 Face_haixiu）
   ② 震动 vibrate [[100, 0.3]]（Android/iOS 分支）
   ③ 执行 IK 动作（查 dorm3d_ik → controller）
   ↓ 并行：downTimer 每 1 秒累加 touchCount
touchCount ≥ 100 → 黑屏过渡 → REPLACE_IK_STATUS → 播 heartbeat_enter_anim
   ↓ 退出
用 topCount（历史最高）查 heartbeat_favor 三分档 → TRIGGER_FAVOR
```

### 6.1 好感度规则（`dorm3d_touch_data`）

```json
{"id":101,"heartbeat_enable":1,"default_favor":1001,
 "heartbeat_favor":[[0,1011],[50,1012],[100,1013]]}
```

- `heartbeat_enable > 0` → 有心跳小游戏（计数累积）
- 否则 → 进一次给一次 `default_favor`
- 结算时按 **topCount** 查档：≥0→1011，≥50→1012，≥100→1013

### 6.2 触摸模式下的两个关键切换

- **碰撞体换装**：进入时 `setActive(ladyCollider, false)` 关整体碰撞体，
  开启 `ladyTouchColliders` 细部位碰撞体 → 这就是"平时点不中、进模式能点准"的原因
- **相机**：`CinemachineFreeLook` 存在 → 自由环绕；否则固定视角

## 7. IK 的真实情况（本节是本调研最反复的地方）

### 7.1 已确认

- `dorm3d_ik.json` 的 `controller` 字段（180 个唯一名，如 `ChairRightHandIK`）
  **确实是场景里的 GameObject 名**——天狼星场景包实测存在
  `ChairRightHandIK` / `BedLeftThighIK` / `Stool` / `StoolIKCamera4`
- 天狼星场景组件统计含：

```
FullBodyBipedIK     15
IKExecutionOrder    15
EditorIKLayer       15
DriveModifiedBone   20
MagicaCloth          3   MagicaCapsuleCollider  3
```

`FullBodyBipedIK` / `IKExecutionOrder` 是 **Final IK 插件**的类名。

### 7.2 但脚本拿不到

```
场景包内 MonoScript 只有 7 个，全是 Bakery（光照插件）
MonoBehaviour 引用中 35 个是 <外部/缺失>
二进制里搜 FullBodyBipedIK / FinalIK / AnimationRigging 字符串 = 0 处
```

**这 35 个组件的脚本在 `libil2cpp.so` 里**（IL2CPP 编译），
所以**无法原样导入 Unity 工程**——组件实例在，脚本引用断了。

### 7.3 结论

| 判断 | 说明 |
|---|---|
| 游戏**没有用** Animation Rigging | 无 `RigBuilder`/`TwoBoneIKConstraint` 痕迹 |
| 大概率用 **Final IK** | 类名一致，但脚本不可得 |
| **IK 求解必须自己实现** | 或烘焙成动画 |
| 但**算法是公开的** | CCD / FABRIK / 两骨骼闭式解，Three.js 官方带 `CCDIKSolver` |

**不要为这事买 $70 的插件再重配 15 套 IK 系统**——收益远低于成本。

## 8. 100% 还原的可行性分级（用户明确问过"哪些能百分百"）

| 方案 | 还原度 | 成本 | 说明 |
|---|---|---|---|
| **① 进游戏** | **100%** | 30 秒 | 唯一无损方案（`D:\azur lane\Test` 已有） |
| **② Unity + 原版资产 + 原版插件** | 95–98% | ~$200 插件 + 1 个月 | 需 Final IK / Bakery / MagicaCloth 同版本，且 35 个组件要手工重挂 |
| ③ 烘焙成动画 | 93–95% | 2–4 周 | 姿势固化，失去实时拖拽与布料 |
| ④ Three.js 重写 | 85–90% | 2–3 周 | URP 着色器 / Bakery 光照 / 布料无法复刻 |
| ⑤ 跳过 IK 只播动画 | 80% | 3–5 天 | 点击反应正常，缺"手搭椅背"类姿势 |

**为什么除①外都到不了 100%**：100% 依赖「原版引擎 + 原版资源 + 原版插件」三样齐备，
而插件在 IL2CPP 里拿不到。唯一三样齐备的方式就是跑原版客户端。

## 9. 尚未验证的 3 件事（下次接手的入口）

按优先级，前一件不通就不用做后一件：

| # | 待验证 | 方法 | 成本 | 判据 |
|---|---|---|---|---|
| 1 | **动画是否已含完整姿势** | 导 `SitH` 或 `hudong` 类 AnimationClip 的骨骼关键帧 | 30 分钟 | 若已含 → 路径⑤够用，不用 IK |
| 2 | 房间 FBX 导出保真度 | AssetStudioMod 导 `bathroom`(2.4MB) 与 `map_yuanchou_01_scene`(16.5MB) | 10 分钟 | 看 LOD 重影与材质 |
| 3 | `action_trigger: [3]` 是否为解析问题 | 651 条全为 `[3]`，需对照 Lua 用法确认 | 30 分钟 | 是解析 bug 则缺触发条件 |

**第 1 项是关键分水岭**：动画已含姿势 → 3–5 天可出成果；缺 → 才需要投 IK。

### 9.1 已知的坑（进场前先看）

- **角色包 292.6 MB / 121,195 对象**，浏览器直接加载不可能，**必须先减面/LOD 裁剪**
- **LOD 会丢**：Unity 官方确认 FBX Exporter 不导 LODGroup（格式不兼容），
  246 个 LOD 组会变成多层重叠 → 视觉重影
- **版本差**：本机客户端 `version.txt` = 9.7.395，社区 LuaScripts CN 已到 9.7.416，
  配置里可能有本地没有的房间/家具
- **`files/` 现在是 junction**：`D:\Azur Lane Assets\files` → `D:\备份\files`。
  `.gitignore` 忽略 `files/`，换机器要重建或改 `AL_ASSETS_ROOT`
- **adb 连不上**（本次实测 `adb devices` 为空），`mumu_sync.py` 依赖它；
  `libil2cpp.so` 在 APK 的 `lib/arm64-v8a/`，**不在 `files/`**，`mumu_sync` 拿不到

## 10. 相关命令速查

```bash
# 配置表（已落地 D:\AzurLaneData\CN）
# 宿舍相关 58 张
ls D:/AzurLaneData/CN/ShareCfg/dorm3d*.json

# Lua 渲染层（已落地 D:\AzurLaneLuaScripts\CN）
ls D:/AzurLaneLuaScripts/CN/view/dorm3d/system/roomik/
ls D:/AzurLaneLuaScripts/CN/view/dorm3d/system/roomtouch/

# 单件家具 3D 预览（AssetStudioMod GUI，非 CLI）
# 打开：files/AssetBundles/dorm3d/scenesres/res/all_db_props/basepoly/

# CLI 批量导 FBX（保层级/变换/材质，丢 LOD）
D:/AzurLaneTools/AssetStudioCLI/AssetStudioModCLI.exe \
  "files/AssetBundles/dorm3d/scenesres/scenes/yuanchou_db/yuanchouhostel/map_yuanchou_01_scene" \
  -m export -t Mesh -o "Output/Dorm3D/yuanchou" --fbx-scale-factor 1
```

## 11. 一句话交接

**资产有、配置有、逻辑源码有（7/8 层）；缺的只有一段 IK 数学（有免费替代）。**

**别再从零调查**：先跑 §9 第 1 项（动画姿势完整度），那个结果决定后面是 3 天还是 3 周的活。

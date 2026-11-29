# WF-71 Unity 画廊导入新 Live2D 模型——防遗漏自检清单（2026-11-29）

> **为什么有这份清单**：本会话连续漏掉 3 类机制（listener type=2 电视切换、
> revert_idle_index 待机重置、revert_action_index 动作重置），根因都是
> **"按遇到的问题逐个查"而不是"按真源全集枚举"**。凡导入新模型，必须逐条走完。

## 一、导入步骤（必做，按序）

```powershell
# ① 复制原始资源（moc3/model3/physics3/textures/motion）到 Unity 工程
$src = "D:\azurlane-assetbundle-toolkit\Output\Live2D\<MODEL>"
$dst = "D:\azurlane-assetbundle-toolkit\.diag\unity_l2d\Assets\Models\<MODEL>"
New-Item -ItemType Directory -Path $dst -Force | Out-Null
Copy-Item "$src\*" $dst -Force -Recurse

# ② 触发 Unity 自动导入（生成 prefab/controller/asset/maskTexture）
#    batchmode 打开工程即触发；licensing 报错不影响本地导入
Unity.exe -batchmode -quit -projectPath <proj>

# ③ 导出该模型的 l2d 配置（skin id 从 azdata_ship_skin_template.json 查）
py -3 scripts/diag/export_l2d_settings.py <SKIN_ID> <MODEL>

# ④ 切换 Editor 的 ModelKey（AlPrefabScene.cs 顶部常量）
#    private const string ModelKey = "<MODEL>";

# ⑤ 跑机制审计，必须 exit 0 或缺口已判定为"不适用"
py -3 scripts/diag/audit_l2d_mechanisms.py
```

## 二、机制审计（`audit_l2d_mechanisms.py` 覆盖）

脚本自动枚举真源全集，对照 `AlInteractive.cs` 消费点：

| 真源 | 分布 | 已实现 | 说明 |
|---|---|---|---|
| `action_trigger.type` 1~16 | 15 种 | type 2/7 主走 | 见下方"未实现 type" |
| `listener_data.type=1` | 53 行 | ✅ 动作名触发（PlayState→FireListener） |
| `listener_data.type=2` | 68 行 | ✅ 区名触发（OnClick→FireAreaListener，电视切换） |
| `listener_data.type=3` | 7 行 | ❌ 未实现（需查语义） |
| `revert_idle_index` | 120 行 | ✅ 待机切换重置 |
| `revert_action_index` | 44 行 | ✅ 动作变化重置 |
| `action_trigger_active.idle` | — | ✅ 动作播完回落目标 |
| 其余字段 | — | ✅ 见审计输出 |

## 三、已知未实现（判定为低价值/不适用，有据）

| 字段 | 行数 | 判定 | 依据 |
|---|---|---|---|
| `gyro` | 14 | **不适用** | 手机重力感应，Unity 桌面无对应硬件 |
| `shop_action` | 91 | **低优先** | 商店展示动作，秘书舰交互不用 |
| `offset_circle` | 1 | 低优先 | 圆形拖拽区域，仅 1 行 |
| `react_condition` | 57 | **待评估** | idle_on/idle_off：某待机下才响应；需用户确认是否影响观感 |
| `react_pos_x/y` | 75/44 | **待评估** | 视线/反应目标位置；同上 |
| `listener_data.type=3` | 7 | **未知** | 需反汇编确认语义 |

⚠️ 上表"待评估/未知"项在**导入新模型后必须重新核对**：若新模型大量使用，就必须实现。

## 四、验证判据（机器 + 目视）

```powershell
# 机器判据（不占 Unity）
py -3 scripts/diag/audit_l2d_mechanisms.py     # exit 0
py -3 scripts/diag/audit_l2d_logic.py <model> <skin>  # 动作/参数/回落全过

# 运行时日志（启动 Unity Play Mode 后确认）
#   [AL] 真源载入: 判定区=N 动作型=N ...
#   [AL listener] <参数> 就绪（监听 N 组动作事件）   ← type=1/2 都应出现
```

**视觉效果最终判据 = 用户目视**（§585）。我的像素对比只当参考。

## 五、踩坑记录

1. **JsonUtility 不能把嵌套数组反序列化成对象字段** —— listener.change
   `[[2,["touch_idle11"],12]]` 会变成 op=0/value=0/actions=空。
   导出脚本已展开成对象数组，别改回去。
2. **相机取景不要按 bounds** —— bounds 会被离群部件撑大 28 倍。
   统一用 `ortho=9.899 pos=(0.61,1.43,-19.80)`（用户验证对两个模型都正常）。
3. **等待判据要 > 动作时长 + smooth** —— touch_idle11 clip=12.5s + smooth 6.75s，
   等 4 秒测"播完"会读到假值。
4. **revert_idle_index 真源是字符串 `'1'`**，Lua 里 `tonumber==1 → true`；
   不是 bool 也不是数字，导出脚本按此解析。
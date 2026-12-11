# 参考与归档索引

> 这里放**外部来源的原文**与**历史会话归档**。与 `docs/` 下其它文档的区别：
> 本目录的文件是「别人说的 / 过去说过的」，**不是本项目结论**；
> 引用时必须标注来源，冲突时以本项目实测为准。

## refs/ — 外部原文

| 文件 | 来源 | 用途 |
|---|---|---|
| [SIREN_azurlane_true_source.md](refs/SIREN_azurlane_true_source.md) | `Takamiya-reborn/SIREN` `docs/azurlane.md`（27,687 B） | 碧蓝航线 Live2D 运行时结构与交互逻辑的完整技术文档：命中链路、DragMachine 参数机、触发类型、listener 联动、动作门控。16 节 |
| [SIREN_unpack.md](refs/SIREN_unpack.md) | 同上 `docs/unpack.md`（13,140 B） | 资源提取与文件重组流程 |
| [SIREN_test.md](refs/SIREN_test.md) | 同上 `docs/test.md`（20,963 B） | 测试体系说明 |
| [DSHGO_CONVERSATION_20261210.md](refs/DSHGO_CONVERSATION_20261210.md) | `.diag/dshgo_payload.json`（dsh-go 1.4.0 导出，139 entries） | 2026-11-23 起的完整会话：逆向可行性 → 互动画廊横向调研（8 个项目）→ SIREN 遗漏复盘 → 元宝回答核实 → Azure-Gravure vs SIREN → 「有没有比 SIREN 更还原的」 |
| [YUANBAO_ANSWER_20261126.md](refs/YUANBAO_ANSWER_20261126.md) | 元宝分享页 `yb.tencent.com/s/Zmxf2oxx4AjM`（2026-11-26，原链接已不可访问） | 元宝对「有完善互动的画廊项目」的回答原文。**本文件是这一份的唯一副本** |

> ⚠️ **两份元宝对话，别当成一份**（2026-12-11 核实）：
> - `Zmxf2oxx4AjM`（2026-11-26）：横向清单「推荐哪些项目」→ 已归档
> - `rNeXnd5I4d92`（2026-12-10）：技术剖析「SIREN 的精确面与近似面」→ **原文未归档**，
>   只有 [INTEL_SIREN_EXTERNAL.md](../INTEL_SIREN_EXTERNAL.md) 的提炼，且该文已补 2026-12-11 真源核实附录

### 另见：[INTEL_SIREN_EXTERNAL.md](../INTEL_SIREN_EXTERNAL.md)

2026-12-10 已经做过的**合并提炼**（元宝 12-10 剖析 + dsh-go 会话），比本目录的逐字原文更接近结论。
2026-12-11 在其末尾补了「逐条回真源核实」附录，修正了三处说法：

```
① change[i][0] 不是 "mode"，是 {3:相对增量 / 4:绝对赋值}（live2ddrag.lua:147-151）
② listener_data.type 不是 "通道号"，是"被监听的事件类别"（ON_ACTION_* 常量）
③ live2ddrag.lua:43-44 的引用逐字准确（DRAG_WITH_PARAMETER_MOVE=13 / DRAG_MOVE_DOWN_UP=14）
```

### 关于 SIREN 定位（多轮调研的一致结论，2026-12-11 归档时复核）

```
SIREN   = 唯一做到「客户端互动逻辑级」复刻的开源项目
          逆 Il2CppDumper dump 的 C# + Lua 快照，TS 重生参数机/命中/拖拽/转场
其余全部 = 渲染层（播放动作 + SDK 默认 hit / 手描 hotarea）
唯一比 SIREN 更「还原」的是游戏客户端本体，那是原版而非项目
```

`docs/azurlane.md` 的价值在于：它把**成品该长什么样**写清楚了。
本项目实现交互层时，应拿它的 §6/§7/§10/§11 当验收清单 —— 但**不是权威**，
它自己也可能没完全还原游戏（见项目记忆 2026-12-08 关于 d27 的判断）。

### 关于元宝那份回答的可信度

```
✅ 结构判断正确：网页版查看器还原的是解包出的 moc3/贴图/动作，
   而游戏交互是逐皮肤写在 ship_l2d.lua / live2dextend.lua 里
✅ 它列的 3 个网页项目（CatToCat / nova1751 / alg-wiki）经 GitHub API 核实存在
⚠️ 它给的数字（6149 立绘 / 3193 皮肤组 / 271 模型 / 14 动作）转引自 README，未独立复核
⚠️ alg-wiki 项目源在 gitgud.io（403 抓不到），仅 GitHub 镜像
❌ 抓取时原文有截断（`catalog` 顺序刷新说明处），非完整全文
```

## 使用规则

1. **引用要标来源**：`SIREN 文档 §7 说……` 而不是 `我们知道……`。
2. **冲突以实测为准**：外部文档与游戏实测不符时，实测优先（项目记忆 2026-12-08 的教训）。
3. **不要把归档当结论**：`DSHGO_CONVERSATION` 里那段「没有比 SIREN 更还原的」是 2026-11-26 的调研结论，
   项目本身已经在这条线上走了很远（真源 lua + 实测判据），不能拿它反过来限制本项目。

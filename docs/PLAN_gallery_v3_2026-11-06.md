# 建立画廊的完整方案（重定版 · 已并入外部经验）

> **本文档是画廊/Laper Live2D 还原的权威方案。**
>
> **来源**：2026-11-06 13:45 生成于会话历史
> （`session-3c2656ea-e1bd-422f-9d62-9f2eb376135e`，seq 40027）。
> 此前只存在于 DSH 会话记录里，**仓库无副本** —— 会话一旦被清理就永久丢失，
> 故于 2026-11-09 18:xx 落成文档（逐字保留原文，仅补本文头部与末尾的现状核查）。
>
> **与其它两份计划的关系（重要，别用错）**：
>
> | 文档 | 定位 | 权威性 |
> |---|---|---|
> | **本文（V4，重定版·已并入外部经验）** | **目标定义 D1-D5 + 治本顺序 + 停止条件** | ✅ **执行以本文为准** |
> | `PLAN_live2d_v2_2026-11-04.md`（V2，阶段 A-F） | 方法论版：怎么建闸门、怎么提真源、判定区怎么建 | ⚠️ **补充**：它的阶段 C（判定区 C1/C3/C4）是本文的盲区，需并入执行 |
> | 「建立画廊的完整计划（重定版）」（V3，4756 字符） | V4 的前一版 | ❌ 已被本文取代 |
>
> V4 相对 V3 的自我修正（原文末句）：
> 「已并入 7 条外部经验（其中我之前漏掉 3 条：CubismParameterStore、VTS 叠加顺序、
> VTS 退回语义），并修正了我 4 处错误判断（真源多 owner、写者减少次数、
> 48→实际 23+15+4、覆盖率口径）。」

---

## 〇、目标定义（先确定这个，否则方案会偏离目标）

**你的标准：浏览且与游戏对齐。**

拆成可判定项：

```
D1 显示：模型能正常打开，不缺件、不黑、不糊、不歪
D2 动作：点判定区 → 播游戏里对应的那个动作（点哪儿播哪儿）
D3 待机：待机循环正常，不卡、不闪、不跳
D4 切换：换模型/换皮肤/切待机不崩、不残留
D5 字幕：动作对应的台词与语音同步（游戏里有的才有）
```

**不在这 5 条里的，一律不做**（例如 T1 丝袜细节、92.3% 多余写、覆盖率）。

---

## 一、三个前提（先认清，否则方案不可信）

```
前提 1：游戏有三层，我们只复刻了第 3 层
  第 1 层 Unity 组件（C# Live2dChar/Animator/Physics）← 在 files/il2cpp/libil2cpp.so (116 MB)
  第 2 层 游戏脚本（C# 逻辑）                      ← 符号在 files/il2cpp/Metadata/global-metadata.dat (17 MB)
  第 3 层 配置表（ship_l2d.json 2505 行）           ← 我们复刻了
  ⚠️ 「拿不到」是我的错判 —— 两层都在本地，只是还没 dump

前提 2：结构性根因 = push vs pull
  真源：每帧 1 个 core 写入点，逐对象 pull
  我们：12 个 app.ticker + 4 个事件监听并行 push
       而 vendor 挂 Ticker.shared、我们挂 app.ticker ⇒ **两个独立 rAF 循环**
  ⇒ 「谁在动作之后」从未被保证 ⇒ 只能每帧无条件重写 ⇒ 92.3% 多余写

前提 3：判据比实现更不可靠
  974 个脚本：631 闸门 / 342 打印器
  一个**必抛 ReferenceError** 的函数被 WF-16 报成 areas.ok: true
  ⇒ 现有「已修复」证据链整体不可信
```

---

## 二、对外部经验的采纳情况（逐条对照代码现状）

| 外部经验 | 出处 | 代码现状 | 采纳到哪 |
|---|---|---|---|
| **① 参数更新必须在动画之后** | [Live2D 官方](https://docs.live2d.com/en/cubism-sdk-tutorials/about-parameterupdating-of-model/) | 12 ticker 并行，无保证 | **阶段 1** |
| **② 官方 `CubismParameterStore`** | [官方组件](https://docs.live2d.com/4.2/en/cubism-sdk-tutorials/parameterstore/) | **0 处**，手搓 `_savedParameters` **22 处** | **阶段 1** |
| **③ VTS 叠加顺序：先全部 Multiply 再全部 Add** | [VTS Wiki](https://github.com/DenchiSoft/VTubeStudio/wiki/Interaction-between-Animations%2C-Tracking%2C-Physics%2C-etc.) | `blend` 只是标签，`commit` 里**故意不执行**；而 `mode=2` 有 **195 行** | **阶段 1.3** |
| **④ 官方三事件 `afterMotionUpdate`** | [issue #15](https://github.com/guansss/pixi-live2d-display/issues/15#issuecomment-753403978) | `beforeMotionUpdate`=1 / `afterMotionUpdate`=**0** / `beforeModelUpdate`=14 | **阶段 1** |
| **⑤ VTS「退回」语义** | 同上 | `交接`=0，只有我们自己的 `_fallbackOnce` | **阶段 2** |
| **⑥ Dimbreath 可复现源** | [GitHub](https://github.com/Dimbreath/AzurLaneData) | 本地已有 il2cpp 两层 | **阶段 0.5** |
| ⑦ 工业标准 6 层 value-provider | 同上 | 6 个数字优先级，无「活跃」概念 | 阶段 1 结构参照 |

---

## 三、阶段 0｜恢复当前环境 + 停止浪费（半天，零风险）

| # | 做什么 | 验收 |
|---|---|---|
| 0.1 | 修 `drawAreas()` 未闭合注释 | ✅ **已完成**（`verify_areaviz.py` 3/3，含阴性有区分力） |
| 0.2 | 恢复服务器 8777 + `deploy --relink`（硬链已断 5/6） | `deploy --check` exit 0 |
| 0.3 | vendor 台账：**改台账不重下**（会丢 MultiplyColor 补丁） | `fetch_gallery_vendor --check` exit 0 |
| 0.4 | 归档 779 孤立脚本（974→~200）+ 切分 22,729 行文档建索引 | 主文档 ≤3000 行，§193 能在 10 秒内检索到 |

**0.4 不是“清理磁盘”，是防遗漏的地基**：我今天花 1 小时重新取证“一只鞋”，而 §193 早就写对了，就是找不到。

---

## 四、阶段 0.5｜dump il2cpp 符号表（半天，**回答“还有多少一只鞋”**）

```
① Il2CppDumper 处理 global-metadata.dat + libil2cpp.so
② 输出：所有类名/方法名/字段名（第 2 层）+ 组件结构（第 1 层）
③ 目标回答：哪些参数是「只在 C# 代码层控制」的，我们机制层碰不到
⇒ 一次性给你「还有 N 个像一只鞋这样的问题」的准确数字
```

**⚠️ 这一步不是浏览的前提**，但它决定阶段 3 是否值得做。

---

## 五、阶段 1｜修 push 模型（**收益最大的单点**，3~4 天）

**不加新机制，只把已有执行器挂到正确位置。**

```
1.1  A/B 二分落点：afterMotionUpdate vs beforeModelUpdate
     ⚠️ 前者可能被紧随的 saveParameters() 吃掉 ⇒ **必须实测二分，不能猜**
1.2  用官方 CubismParameterStore 替代 22 处手搓 _savedParameters   ← 经验②
1.3  commit 改成「Override → 全部 Multiply → 全部 Add」              ← 经验③
     现状：`if(blend===ADDITIVE||MULTIPLY){ v=c.val; }` ⇒ **从未执行**
     影响：**mode=2 的 195 行全被当 Override** ⇒ 参数值本身就错
1.4  门改成读「参数组件自己的 target」（不读 core，帧末 loadParameters 会覆回存档）
1.5  afterMotionUpdate 捕获「曲线写了哪些参数」⇒ 曲线成为正式一层         ← 经验④
```

**验收（6 条，全自动）**
```
A-1 多余写率 92.3% → **< 5%**
A-2 已到达态：连续 30 帧，同一参数**写 0 次**
A-3 追赶态：连续 30 帧，写 30 次
A-4 帧内存活：afterMotionUpdate / beforeModelUpdate / loadParameters 之后三处值**必须相同**
A-5 mode=2 那 195 行：Additive **真的生效**（值 = 当前 + 目标，不是直接替换）
A-6 阴性：故意把门关掉 ⇒ A-1 必须回到 92% 附近（证明门真的在起作用）
```

**风险**：落点选错 ⇒ 姿势停在上一个动作的残留（脚本注释有实测反例：手掌不可见）。**所以 1.1 必须先做二分。**

---

## 六、阶段 2｜封 core（**防复发**，2 天）

```
23 处直写 → 0（每批只改 3~5 处，逐批跑 WF-16）
4 处 `_savedParameters[]=` 直写一起清
封掉后：**运行时 throw**（在用户浏览器里崩，不是只在测试里红）
```

**验收**
```
① 静态：setParameterValueById 在白名单外 = 0
② 运行时：distinct caller_site = 1
③ **我故意加一条写者 ⇒ 页面必须当场抛错**（证明闸门拦得住）
```

---

## 七、阶段 3｜规则化（**一次消一类**，2 天）

**全库只有 3 处“按参数名硬编码”：**

| 硬编码点 | 现在 | 改成规则 | 消掉 |
|---|---|---|---|
| `CONST_SKIP_PARAMS` | `{'KissShow','ButtHeart1'}` 两个参数名 | 玩家可控开关类（`type∈{2,7}` 且 `kind∈{circle,drag}`）一律排除定值曲线 | **T1 丝袜固定** |
| `COSTUME_FOLLOW` | 只有 `ougen_8` | 驱动集交集非空 ⇒ 该联动（自动扫 264 模型） | 全库联动缺失 |
| `_REL_SKIP` | 3 个参数名 | 构图参数识别（`idle8/9` 特征） | 防御性，保持 |

**⚠️ 顺序硬约束**：`CONST_SKIP_PARAMS` **必须在阶段 1 之后改**。
否则复现实测反例：「关掉定值曲线 ⇒ 姿势停在上一个动作残留 ⇒ **有些动作手掌不可见**」。

---

## 八、阶段 4｜真值判据（**治“100% 覆盖但仍报 bug”**，2 天，可与阶段 1 并行）

**不需要你提供录屏。**

```
build_behavior_spec.py   只读 azdata + lua + 曲线表，**绝不读我们的前端**
                         ⇒ 全库 2505 行自动生成规格表
eval_behavior_spec.py    拿规格表判前端
                         ⇒ **通过率取代覆盖率**成为唯一 KPI
```

**验收**：全库通过率 ≥95%，不通过项自动列清单（那才是真缺口）。

---

## 九、阶段 5｜浏览体验收尾（1~2 天）

```
① 12 ticker → 2（vendor 链 + 一个只写 DOM 的 UI ticker）
② stateTick 被 commit 吸收后删除
③ motion_curve_sets.json 38.5 MB 按模型懒加载
④ index.html 分段标题 + 自动符号索引（**不拆文件**）
⑤ 按 D1~D5 逐条人工验收
```

---

## 十、明确**不做**的（每条都有实测理由）

| 不做 | 理由 |
|---|---|
| 拆成多文件模块 | 硬链 × N 要重做部署；`file://` 双击被 CORS 拦；**46% 注释是唯一说明书** |
| 「每参数唯一 owner」硬约束 | 真源自己就有 **33 处**同皮肤同参数多行（`xinnong_4/JH5` 各 7 行）⇒ 前提错 |
| 追求逐帧像素一致 | physics3 求解器/步长不同 ⇒ 差异率永不为 0（实测整图 6.01%） |
| 手搓 `_savedParameters` | 官方有 `CubismParameterStore` |
| 在 `app.ticker` 挂新写者 | 与 vendor 的 `Ticker.shared` 是不同 rAF 循环 |
| 把 port 覆盖率当 KPI | 口径漂移（manifest 237 vs STATUS 188）、`__l2*` 出口可冒充实现 |
| 再找「Groups」真源 | 游戏数据里不存在，硬编码是正确的 |

---

## 十一、如果只能做三件事

```
① 阶段 1（3~4 天）—— 不加机制只挪位置，一次消：跨ticker时序 / 存档双源 /
                     多余写92.3% / mode2未执行 / 表缺失翻转
② 阶段 4（2 天，可并行）—— 唯一能治「覆盖率100%但用户仍报bug」的药
③ 阶段 2（2 天）—— 封 core，让「顺手加写者」第一次运行就崩
```

---

## 十二、“完善”的停止条件

```
① 写参数通道 = 1，且有运行时闸门（我故意加一条 ⇒ 当场抛错）
② 规格表通过率 ≥ 95%（全库 2505 行自动判）
③ D1~D5 你逐条验收通过
```

**三条都做到才算完善。现在三条都是 0。**

> 📌 **停止条件③的具体化**：D1–D5 每条拿什么证据、怎么算过、容差多少，
> 见 [D1-D5_可执行判据.md](D1-D5_可执行判据.md)。
> 「人工验收」在原方案里只是一个待办；那份文档把它拆成了可机器判的条目（M/H/X 三级）。

---

## 十三、物理做不到（不画饼）

```
· Unity Animator 多层权重 ⇒ motion3（单层）不可表达
· physics3 逐帧数值 ⇒ 求解器/步长不同，永不一致
· 真源 math.random 无种子 ⇒ 单帧组选择不可复现，只能比分布
· Web Cubism Core 无「带 blendMode 的单次写入」⇒ mode 必须自建组件层
```

---

## 十四、需要你决定的事项

**按什么顺序做？**

```
A. 阶段 0（半天）+ 阶段 1（3~4 天）         ← 我建议：先能用，再修地基
B. 阶段 0.5（半天 dump il2cpp）先回答"还有多少机制问题"
C. 阶段 4（规格表）先把判据建起来
```

**我建议 A**：阶段 0 让你今天就能打开看；阶段 1 是所有结构性问题的共同解。0.5 和 4 都是“回答/度量”，可以在 A 之后插。

---

**这份计划已并入 7 条外部经验（其中我之前漏掉 3 条：CubismParameterStore、VTS 叠加顺序、VTS 退回语义），并修正了我 4 处错误判断（真源多 owner、写者减少次数、48→实际 23+15+4、覆盖率口径）。**

<!-- 以上为 2026-11-06 13:45 原文，逐字保留。以下为 2026-11-09 18:xx 落库时补的现状核查。 -->

---

## 附录：2026-11-09 实地核查（本文落库时的真实状态）

> 目的：防止「阶段工作做了」被误读成「停止条件达到了」。
> 方法：`git log -S` 查提交、`grep` 查代码、实跑闸门。**每条都给出证据位置。**

### A. 各阶段工作项完成度（"做没做"）

| 阶段 | 工作项 | 状态 | 证据 |
|---|---|---|---|
| 0.1 | 修 `drawAreas()` | ✅ | `verify_areaviz.py` 3/3 |
| 0.2 | 服务器 + 硬链 | ✅ | `deploy_gallery.py --check` = **同 inode 6/6，漂移 0** |
| 0.3 | vendor 台账 | ✅ | `gallery_src/vendor/MANIFEST.json` 6882B，`--verify` 通过 |
| 0.4 | 归档 + 文档索引 | ✅ | `docs/INDEX.md` **408 行 / 168 章**（2026-11-09 重建） |
| 0.5 | il2cpp 符号面 | ✅ | `docs/spec/il2cpp_symbols.txt` 2075312B |
| 1.1 | A/B 二分落点 | ✅ | `index.html:10567` `mdl.internalModel.on('afterMotionUpdate', stateApply)` |
| **1.2** | **CubismParameterStore** | ❌ **未做** | 代码 0 处；`git log -S "CubismParameterStore"` **0 条**；手搓 `_savedParameters[` 仍 6 处直写 |
| 1.3 | commit 执行 blend | ⚠️ 需复核 | `ADDITIVE` 字样在，但 V4 说原实现「故意不执行」；A-5 判据（mode=2 那 195 行真的 Additive）**未验** |
| 1.4 | 门读 target | ✅ | `parameterTargetValue` 相关逻辑在场 |
| 1.5 | 捕获曲线层 | ✅ | `afterMotionUpdate` 13 处引用 |
| 2 | 封 core | ⚠️ **部分** | `__l2WriteCensus` 存在（提交 `5fcef15 阶段2第一步`）；但 `setParameterValueById` 仍 **31 处疑似真实直写**（排除明显注释后） |
| 3 | 规则化 | ✅ | `CONST_SKIP_PARAMS`/`COSTUME_FOLLOW`/`_REL_SKIP` 均在（提交 `55c33ac` / `c01abf2`） |
| 4 | 真值判据 | ⚠️ **分母不符** | 见下 B 段 |
| 5 ①②③ | ticker 收敛 / stateTick 删除 / 懒加载 | ❓ 未逐项验 | `app.ticker` 仍 **18 次**、`Ticker.shared` 5 次 |
| **5 ④** | **index.html 分段标题 + 符号索引** | ❌ **未做** | `<h2>/<h3>` 计数 = **0** |
| **5 ⑤** | **D1~D5 逐条人工验收** | ❌ **从未做** | 全库文档搜 `D1..D5` 验收记录：**0 命中** |

### B. 阶段 4「通过率 100%」的口径问题（这条最容易误读）

```
2026-11-09 02:47 提交 72604e0 写「真通过率 100.0%（33/33）」——数字是真的。
但它用的 spec 文件是：
  docs/spec/behavior_spec.json        35 条（judged 33）
而本文阶段 4 要求的分母是：
  ship_l2d.json 全库 2505 行
⇒ 实际还有 docs/spec/behavior_spec_multi.json 2410 条，**从未跑过全量**

同期实测（同一批 state_set 子集的 80 条）：
  2026-11-09 16:24  .diag/s867_ku80.json
  PASS 29 / FAIL 0 / CONFOUNDED 36 / NO_DISCRIMINATION 15 / ERROR 0
  pass_rate = null（闸门强制：有 15 条结构上不可判 ⇒ 拒绝输出合并百分比）
⇒ 结论：可判条目上产品 0 缺陷，但「全库 ≥95%」这条停止条件**仍未达成**
```

### C. 停止条件三条的实际状态

```
① 写参数通道 = 1 + 运行时闸门「加一条就抛错」  → ❌ 仍有 31 处疑似直写
② 规格表通过率 ≥95%（全库 2505 行）            → ❌ 只跑过 35 条 / 80 条子集
③ D1~D5 逐条验收                              → ❌ 从未做
```

**⇒ 按本文第十二节，三条都是 0 ⇒ 不得声称「完善」。**

### D. 用户 2026-11-09 反馈的两个现象，与本文的对应关系

| 现象 | 本文对应项 | 为什么当时没解决 |
|---|---|---|
| **互动区的判定仍有问题** | **D2「点判定区 → 播游戏里对应的那个动作」** | D1~D5 从未逐条验收（5 ⑤ 未做）；且判定区行为规格化（V2 阶段 C1/C3/C4）从未执行 —— 这是本文的盲区，需用 V2 补充 |
| **首页有一大段分段导航，非常碍眼** | 阶段 5 ④「分段标题 + 符号索引」 | 该项未做（`<h2>/<h3>` = 0）。当时的判断理由「8.5ms ≪ 100ms」是**性能判据**，回答的是「卡不卡」，而用户问的是「丑不丑」—— 判据选错了物理量 |

**判定区真源补充**（2026-11-09 实测，避免下次重走）：
```
live2d.lua:585-604  onPointDown
  if #drags>0 and liveCom:GetDragPart()>0 then
      slot2 = GetDragPart()        -- 只返回一个下标
      slot3 = dragParts[slot2]     -- 一个区名
  ⇒ 真源只有一条链，只看 GetDragPart() > 0，**没有可见性/边界判定**
⇒ GetDragPart 的实现在 C# 侧（CubismRaycastable），不在 Lua
  live2dpainting.lua 只有通道常量 ON_ACTION_DRAG_CLICK = 2，没有命中计算
⇒ 要做 C1「区 → 动作/参数/联动/无」的规格化，必须 dump il2cpp（本文阶段 0.5）
```
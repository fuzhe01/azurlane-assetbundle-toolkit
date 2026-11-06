<!-- 2026-10-19 画质与回落历史注记 | 原 PROJECT_STATUS.md 第 230-235 行 | 逐字外迁 2026-11-07 -->

> 本文件是 `PROJECT_STATUS.md` 的逐字外迁块（无删改、无压缩）。
> 主文档对应位置已改为一行索引（含本文件名）。

---

> ▸ **画质验收（2026-10-19）**：Live2D 2x 通过（DPR=2 时 buffer=2.00×CSS）；**Spine 此前每帧 DPR 校正是假绿灯**——`SceneRenderer.resize()` 把 buffer 改回 CSS 尺寸，DPR=2 仍 1.00×，已修（§123），改后 2.00×。旧探针只在 DPR=1 下测，现已默认 `--dpr 2`。
> ▸ **Live2D 颜色（2026-10-19，§125/WF-38）**：0.4.0 运行时丢弃 per-drawable `MultiplyColor/ScreenColor` ⇒ 170 个 multiply=[0,0,0] 的层被画成原色（ougen_8 idle8 分割线虚影）、3 个 screen=[1,1,1] 的层没白填充（touch_idle17 倒酒）。已给 0.4.0 打最小补丁（三个 fragment shader + 按 drawable 绑 uniform），补丁副本入库并由 MANIFEST `local` 源供应；`hit_verify ougen_8` WIRING=0。
> ▸ **touch_idle* 回落修正（2026-10-19）**：15% 闸门只约束长动作；`touch_idle*` 无条件回 best（全库 1,945 条中 **148 条**因此从默认 idle 切到对应变体）。
> ▸ **2026-10-19 续修**：① 裁剪遮罩缓冲按 `N ≥ 长边×√maskCount` 自动取 2 的幂（ougen_8 mask=8192；阶梯显著变细，硬 alpha 边缘仍在，见 §127）；② 回落按用户要求**回退到 10-17 三层语义**（idle 循环 / touch_idle 用 norm、touch_drag 用 raw_sse 查表 best（不做覆盖度排除）/ 长动作默认 idle）+ ticker 看门狗（解决卡最后一帧）；③ `build_gallery_index.py` 写 index 前自动刷新 `motion_chain.json`；④ 开场 login（**默认开**，FORCE；设置可关）与眼神跟随（默认开，LOW ticker 写 `ParamEyeBallX/Y`）；⑤ 拖拽互动区补全（ougen_8 30+14=44，Ctrl/⌘+左键拖拽触发 touch_drag，普通拖拽仍平移）；⑥ 60 模型截图抽检（60/60 加载成功，夜间/黑底场景为模型本身）。
> ▸ **画质补丁（2026-10-19）**：静态立绘默认上限改 **1:1**（不再二次放大，小图留白）；Spine 开 **MSAA**（`antialias:true`）。
> ▸ **CG 入画廊（2026-10-19）**：`CG_v2` 235 张由 `build_gallery_index.py` 写成 `skin.cg`，并生成 `thumbs/<key>_cg.webp`；`gallery_index_diff_check --allow-skin cg` 只允许这 235 条变化。硬链去重 45 文件/201.8MB 已执行。

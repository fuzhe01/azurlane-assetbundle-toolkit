# 12 项功能验收清单（用户操作版）

> 用法：打开画廊，按下面「怎么看」逐条对照。每条都给了**看什么**和**不对时怎么关掉开关**。
> 全部开关都是 `window.xxx`，在控制台输入即可；不会破坏数据。

---

## 准备

打开 `http://127.0.0.1:8777/gallery_v2/index.html?ship=ougen_8`（或任选皮肤）。
按 F12 打开控制台。

---

## 1. P0 提示图标层

- **看什么**：模型上出现小图标（光斑/圆环/箭头），标在可交互部位
- **判据**：图标落在角色身上（画布内），不是挤在角落
- **不对时**：`window.__l2IconStop()` 可停掉
- **已知**：只显示画布内的区；出画区不显示（与 SIREN 行为一致）

## 2. P1-1 氛围层（effect 常驻叠加）

- **模型**：`adaerbote_2`（effect 曲线多）
- **看什么**：待机时垂发/布帘等**持续微摆**，不是完全静止
- **判据**：控制台 `window.__l2AmbientDbg` 应显示 `loaded:true, curveN>0`
- **不对时**：`window.__l2AmbientOn=false` 关闭（对照：关闭后应静止）

## 3. P1-3 点击涟漪

- **看什么**：在画面上点一下，出现一圈扩散的光环 + 几个飞散菱形
- **判据**：约 0.5-0.6 秒后自然消散
- **不对时**：`window.__l2ClickFxOn=false`

## 4. P1-4 誓约戒指

- **模型**：`aersasi_2`（有 Paramring）
- **看什么**：控制台 `window.__l2RingOn=true` → 无名指戒指出现；`=false` → 消失
- **判据**：开关能控制戒指显隐

## 5. C 调色板

- **模型**：`wuzang_3`（有 BANZI 面板 + 4 色轴）
- **看什么**：`window.__l2PaletteDbg` 显示 `mounted:true, axes:[4个], panelIdx>=0`
- **试用**：`window.__l2PaletteCycle('touch_drag11')` 连调三次 → 返回 1 → -1 → 0
- **不对时**：`window.__l2PaletteOn=false`

## 6. P2 carry（连续摆位）

- **看什么**：播一个动作让它自然结束，画面**不应弹回原位**（保持动作末尾的构图）
- **判据**：`window.__l2CarryDbg` 显示 `clips>0`；`window.__l2CarryApplied` 有计数
- **不对时**：`window.__l2CarryOn=false`

## 7. P3 click_cd（点击冷却）

- **模型**：`mojiaduoer_3`（有 click_cd 数据）
- **看什么**：连点同一个区，1 秒内的重复点击应被吞掉（不会连播）
- **注意**：只在游戏模式生效；画廊模式可能不拦

## 8. P3 type13 参数从动轮

- **模型**：`qiye_10`
- **看什么**：该区参数值接近设定值时点它 → 播对应动作；远离时不播
- **验证**（控制台）：把参数设成目标值再 `__l2FireTrigger('TouchDrag4')` → 应返回 ok:true

## 9. P3 下棋小游戏

- **模型**：`suweiaitongmeng_3`（9 格井字棋）
- **看什么**：点棋盘格 → 我方落子 + AI 立刻应一手（棋盘上出现正负两种标记）
- **判据**：连点太快（1 秒内）应被限频吞掉
- **不对时**：`window.__l2Xiaqi=false`
- **注意**：这 9 格在画布外，可能点不到（与 SIREN 同样问题）

## 10. D 待机回落确定性

- **看什么**：同一动作连播 3 次，每次回落的待机**应该一样**（不再随机跳）
- **判据**：`window.__l2DetFbHits` 递增、`__l2DetFbMiss` 不增
- **不对时**：`window.__l2DetFallback=false` 退回随机（对照）

## 11. 4x MSAA（分屏线锯齿软化）

- **模型**：`ougen_8`（播 `idle8` 出分屏）
- **看什么**：分屏线边缘是否比之前柔和（有灰色过渡，不是硬阶梯）
- **判据**：`window.__l2MaskMsaaDbg` 显示 `installed:true, samples:4`
- **不对时**：`window.__l2MaskMsaaOn=false`
- **注意**：不能根治（SIREN 也没解决），只是减轻

## 12. B SIREN 取景公式

- **看什么**：`window.__l2SirenFit=1` 后调 `window.__l2RefitNow()`，模型应缩小约 6%
- **判据**：`window.__l2ModelRef().scale.x` 从 0.21286 → 约 0.19945
- **默认关**：不加这个开关就保持原取景（不影响其它 263 个已验收模型）

---

## 13. 额外：dragScale（拖拽灵敏度）

- **看什么**：拖任意可拖区，位移**应跟手**（之前偏钝 2.5 倍）
- **判据**：`window.__l2DragScale` 约 2.887（取决于窗口宽）
- **不对时**：`window.__l2DragScaleOff=1` 退回

---

## 反馈方式

每条只需说「✅ 对」或「❌ 不对 + 现象」。我会针对不对的项逐个查。

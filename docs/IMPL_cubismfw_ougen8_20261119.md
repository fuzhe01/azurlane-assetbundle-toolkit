# ougen_8 接入官方 Cubism Framework 渲染分支（2026-11-19）

> **状态：完成并验证**。ougen_8 现在显示真正的**双视角分屏**（左俯视特写 + 右平视角色），
> 拖动可改变两视角占比。其它 263 个模型完全不受影响。

---

## 一、为什么要接

### 根因（一句话）

pixi-live2d-display 0.4.0 下，`MoveCamera` 参数**驱动 0 个 drawable**（全 842 件扫描确认），
而官方 Cubism Web Framework 5-r.3 下同一个参数驱动 600 件、产生真分屏。

排除过的（都验证过两边相同）：
```
moc3 SHA256 相同 / core 二进制 SHA256 相同 / 参数名表相同 /
参数值确实写进 core（api + internal array + snapshot 都是 1）/
写入时机正确（afterMotionUpdate）/ update 调用相同（_model.update + resetDynamicFlags）
```
⇒ 差异在 framework 层的 keyform 求值，页面侧无法补。

### 用户铁律（判据）

```
真分屏 = 左右两块是**不同视角**（左俯视特写 / 右平视角色）
假分屏 = 同一画面 + 一条黑线（Param373 的遮罩效果）
旋转   = 整幅画面转角度（Param162，也曾被误判成真分屏）
```

---

## 二、实现

### 文件布局（全部在 Output/，可重建）

```
Output/gallery_v2/vendor/cubismfw/
  viewer.html       独立查看器：加载 core + framework，URL 参数 ?model=&clip=
  framework.js      官方 framework 5-r.3 bundle（199KB，/Resources/ 改为可配置）
  boot.js           兼容保留（逻辑已内联到 viewer.html）
  Shaders/*.vert/.frag   13 个（bundled shader 不需要，保留备用）
  MANIFEST.json     来源/版本/sha256
core 复用 ../live2d/live2dcubismcore.min.js（SHA256 相同，不重复 200KB）
模型资源直接用 ../../../Live2D/<model>/（不复制 30MB）
```

### 构建脚本

```
scripts/deploy_cubismfw_viewer.py    从 .diag/cubism_fw/poc/dist 部署到 gallery_v2
```
PoC 源码在 `.diag/cubism_fw/poc/src`（官方 Demo + 分屏钉住补丁）。

### 主 gallery 接入（`gallery_src/index.html`）

```js
// renderLive2D 内，stopLive2D() 之后
if(sk.key==='ougen_8'){ renderOugen8Official(viewEl); return; }
```

`renderOugen8Official`：
- `viewEl` 放一个 iframe 指向 `vendor/cubismfw/viewer.html?model=ougen_8&clip=idle8`
- pointerdown/move/up 监听拖动 → `v ∈ [-1,1]` → `iframe.contentWindow.__L2D_SET_SPLIT(v)`
- 顶栏 pill 显示「分屏 N%」
- `stopLive2D()` 里清 iframe 与拖动定时器

### 官方查看器的分屏钉住机制

自然播放下 motion/物理每帧覆盖参数 ⇒ 直接 set 无效。方案：
```
boot: 播 idle8 → freeze(true) → stepDraw('MoveCamera', 0)
freeze 态的 LAppModel.update:  pin 写入 → core.update() 算顶点 → 主循环 draw
stepDraw: 设 __L2D_PIN={id:63,v} + 手动 render 一次（保证立刻可见）
```
`__L2D_SET_SPLIT(v)` 供父页/自动测试调用。

---

## 三、验证证据

| 检查 | 结果 |
|---|---|
| 官方查看器三档截图 | `.diag/viewer_standalone/compare.jpg` — 完美双视角分屏 |
| gallery 端到端 | `.diag/e2e_ougen8/compare.jpg` — 拖动前/后，占比 50%→27% |
| 其它模型零回退 | feiteliekaer_4 / aerbien_3 均有 pixi canvas、无 iframe、core 正常 |
| iframe 清理 | 切走后 `fwFrame` 消失、`__fwFrame` 清空 |
| 语法/部署 | check_html_js_syntax OK / deploy_gallery 同步 |

---

## 四、踩坑记录（供下轮避免）

```
1. getParameterIndex(name) 找不到时返回 count（越界），不是 -1。
   必须校验 idx < count，再自遍历 getParameterId(i).getString().s 兜底。
2. boot 判据不能用 state==='loaded'（freeze 等会写它），
   必须看 modelDbg.step.indexOf('CompleteSetup')===0 且 textureCount>0。
3. boot 每轮 goto 会重置加载链 ⇒ 只在 model 不匹配时 goto。
4. freeze 后必须手动 render 一次，否则 canvas 停在上一帧。
5. bundle 里资源根是反引号普通字符串 ` /Resources/ `，
   替换成表达式时不能塞 ${}（会变字面量）。
6. iframe 路径层级：viewer 在 gallery_v2/vendor/cubismfw/，
   到 Output/Live2D 是 ../../../Live2D/（三级）。
```

---

## 五、可维护性

- 新增/重建：`py -3 scripts/deploy_cubismfw_viewer.py`
- 改 PoC 源码后先 `vite build`，再跑部署脚本
- 若要让更多模型走官方 framework：`ModelDir` 加模型名 + boot 的 `?model=` 指定即可
- 契约：`viewer.html` 暴露 `__L2D_SET_SPLIT(v)` / `__L2D_STATE()` / `l2d-ready` 事件

# ougen_8 分屏线：SIREN 为什么"正确"——烘焙机制全量对比（2026-11-30）

> 目标：找出 SIREN 分屏线正确而我们"拖拽效果不对"的根因。
> 方法：**只读对比烘焙数据 + 运行时行为**，不猜、不实测 SIREN 页面。
> 结论先行：**两边烘焙数据和运行时行为完全一致，SIREN 根本没有"拖分屏线"的机制。**

---

## 一、决定性证据：四层全部一致

| 层 | SIREN | 我们 | 结论 |
|---|---|---|---|
| ① 原始配置 `ship_l2d.lua` | 47 行 | 47 行 | 逐字段一致，无遗漏 |
| ② 烘焙 `l2d.json` / `ship_l2d_map.json` | 47 entries，唯一 drag 行 `TouchDrag20→MoveCamera` | 47 行，唯一 drag 行同 | **完全一致** |
| ③ 动作曲线 `idle8.motion3.json` 的 Param373 | `[0, 9.42, 2, 24, 9.42]` | `[0, 9.42, 0, 24, 9.42]` | 值相同；仅段类型 2(Stepped) vs 0(Linear) |
| ④ `interaction.json` 的 Param373 | 38 clips | 38 clips | **38/38 值完全一致**（含 idle8 的 9.42） |
| ⑤ 运行时 Param373（播 idle8） | — | 0 → 9.42（恒定） | 与 SIREN 数据一致 |

## 二、唯一差异：段类型 2 vs 0（无影响）

```
SIREN: [0, 9.42, 2, 24, 9.42]   ← op=2 Stepped
我们:  [0, 9.42, 0, 24, 9.42]   ← op=0 Linear
```

这是项目 `extract_motions.py` 的 `L2D_MOTION_SEGTYPE` 开关（默认关 → Linear）。
但这是 **const 曲线**（起点=终点=9.42），Linear 与 Stepped 求值结果**都是 9.42**
⇒ 对画面**没有任何影响**。

## 三、结论：SIREN 没有"拖分屏线"，它的正确性来自"不拖"

1. **Param373 是 idle8 的固定构图参数**：38 个动作驱动它，只有 idle8 非零（9.42），
   其余全 const 0。它把分屏线固定在 9.42 对应的位置。
2. **SIREN 的 l2d.json 里 ougen_8 唯一 drag 行是 `TouchDrag20→MoveCamera`**
   （range[-1,1]，offset_x=200），和游戏原始配置逐字段一致 —— 与我们的导出完全相同。
3. **SIREN 源码零硬编码**：全 `src/` 搜 `Param373`/`MoveCamera` 零命中 ⇒ 纯数据驱动。
4. **SIREN 的拖拽机必须命中 drawable 才启动**（`gestures.js:88-98` 要求 `zones.length>0`），
   而 `TouchDrag20` 的顶点在画布外 ⇒ **SIREN 里也点不到它**。

⇒ **"SIREN 分屏线可拖"这个观察，最可能是：拖动时 `MoveCamera` 让整幅画面平移，
线的屏幕位置随之改变，被读作"线在动"。** 不是 Param373 被拖。

## 四、我们为什么"效果不对"

我曾实现「画布任意处按下就改 MoveCamera」（臆造，SIREN 无此路径），用户目视"有效果但不对"
⇒ 已撤回（§605）。真实差异不在烘焙，而在**交互层**：
- SIREN：`meshHitTest` 命中具体 drawable 才开机器，拖的是参数机的 `parameterTargetValue`
- 我们：曾改成画布任意处直接平移 ⇒ 手感/语义都不对

## 五、如果要真正还原"拖分屏线"，下一步该做什么（按顺序）

1. **先确认游戏里到底拖的是哪个参数**（唯一可靠途径）：在游戏里拖分屏线，
   看 `Param373` / `MoveCamera` / 其它参数哪个在变。这一步机器判据无法替代。
2. 若确认是某参数，检查它在 `l2d.json` 里是否有 drag 行 —— 没有就说明是渲染层实现。
3. 若确认有 drag 行，按 SIREN 的 `meshHitTest → machineZonesAt → orch.onDown` 精确移植，
   **不要再给单模型打补丁、不要画布任意处接管**。

## 六、已排除（避免下轮重跑）

- ❌ 不是烘焙数据差异（四层全一致）
- ❌ 不是段类型差异（const 曲线，求值相同）
- ❌ 不是 Param373 缺 drag 行（SIREN 也没有）
- ❌ 不是我们漏导配置（47=47）
- ❌ 不是 lipSync / Core 版本（与分屏无关）

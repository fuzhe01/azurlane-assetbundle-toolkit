# Live2D 还原缺口全景报告

> 由 `scripts/diag/report_l2d_gaps.py` 自动生成（只统计画廊实际保留的模型）。
> 数据源：`Output/gallery_v2/l2d_behavior/*.json` × `Output/Live2D/<model>/motion/`
> 画廊模型集：`Output/gallery_v2/index.json` 里 `skin.live2d` 为真的皮肤。

## 汇总

| 指标 | 数值 |
|---|---|
| 画廊里 Live2D 模型数 | 127 |
| 真源动作引用总数 | 2749 |
| **缺失的 motion 引用** | **40** |
| 受影响模型数 | 14 (11.0%) |
| 完全对齐的模型 | 113 (89.0%) |

## 已排除的误报

**`_hx` 变体不参与统计。** 用户 2026-12-09 明确：
> `_hx` 变体是国服特有的，画廊已经过滤了和谐变体，保留的是未和谐原体。

按全量 162 个 l2d_behavior 文件统计会得到 49 个模型 / 3496 条缺失，
其中 26 个模型 / 2714 条是 `_hx` 变体 —— 这些本就不该出现在画廊，属正常。

## 结论

**这 40 条缺失全部是「真源说点了会播这个动作，但产物里没有这个动作文件」。**

表现：用户点这些互动区**完全没有反应，也没有任何报错**。

这不是行为生成器的问题，是**上游 motion 导出缺失**。
逐个手改页面逻辑永远修不到这里 —— 因为页面在找不到动作组时会静默 `return false`。

## 受影响模型（按缺失数排序）

| 模型 | 真源引用 | 实际 motion | 缺失 | 有行为的区 | stateParams |
|---|---|---|---|---|---|
| `buleisite_2` | 17 | 18 | **14** | 17 | 16 |
| `qiershazhi_2` | 18 | 36 | **6** | 20 | 34 |
| `xingdengbao_2` | 9 | 31 | **5** | 11 | 43 |
| `guanghui_7` | 21 | 51 | **3** | 26 | 35 |
| `nabulesi_2` | 26 | 60 | **2** | 42 | 40 |
| `wuzang_3` | 18 | 40 | **2** | 14 | 105 |
| `chaijun_5` | 13 | 38 | **1** | 17 | 51 |
| `feiteliedadi_3` | 10 | 29 | **1** | 10 | 3 |
| `fengyun_4` | 4 | 20 | **1** | 4 | 39 |
| `kewei_4` | 13 | 28 | **1** | 14 | 97 |
| `pizibao_2` | 21 | 38 | **1** | 21 | 11 |
| `shuixinghao_2` | 44 | 80 | **1** | 49 | 13 |
| `tianlangxing_5` | 27 | 51 | **1** | 33 | 14 |
| `xinzexi_3` | 4 | 22 | **1** | 4 | 67 |

## 缺失的动作组明细

### `buleisite_2`（缺 14）

```
touch_idle1, touch_idle10, touch_idle11, touch_idle12, touch_idle13, touch_idle14, touch_idle2, touch_idle3, touch_idle4, touch_idle5, touch_idle6, touch_idle7, touch_idle8, touch_idle9
```

### `qiershazhi_2`（缺 6）

```
touch_drag10, touch_drag11, touch_drag2, touch_drag4, touch_drag6, touch_drag8
```

### `xingdengbao_2`（缺 5）

```
['touch_drag1', 'touch_drag2'], ['touch_drag3', 'touch_drag4'], ['touch_drag5', 'touch_drag6'], ['touch_drag7', 'touch_drag8'], ['touch_drag9', 'touch_drag10']
```

### `guanghui_7`（缺 3）

```
['touch_drag1', 'touch_drag2', 'touch_drag3'], ['touch_drag4', 'touch_drag5', 'touch_drag6'], ['touch_drag7', 'touch_drag8', 'touch_drag9']
```

### `nabulesi_2`（缺 2）

```
['touch_drag1', 'touch_drag2', 'touch_drag3', 'touch_drag4', 'touch_drag5', 'touch_drag6', 'touch_drag7', 'touch_drag8', 'touch_drag9'], ['touch_drag11', 'touch_drag12', 'touch_drag13', 'touch_drag14', 'touch_drag15', 'touch_drag16', 'touch_drag17', 'touch_drag18', 'touch_drag19', 'touch_drag20', 'touch_drag21', 'touch_drag22', 'touch_drag23', 'touch_drag24', 'touch_drag25', 'touch_drag26']
```

### `wuzang_3`（缺 2）

```
['touch_drag11', 'touch_drag12'], ['touch_drag13', 'touch_drag14']
```

### `chaijun_5`（缺 1）

```
['touch_drag1', 'touch_drag2', 'touch_drag3']
```

### `feiteliedadi_3`（缺 1）

```
touch_idle12
```

### `fengyun_4`（缺 1）

```
['touch_drag3', 'touch_drag4']
```

### `kewei_4`（缺 1）

```
touch_idle5
```

### `pizibao_2`（缺 1）

```
['touch_drag5', 'touch_drag6']
```

### `shuixinghao_2`（缺 1）

```
touch_idle21
```

### `tianlangxing_5`（缺 1）

```
touch_drag10
```

### `xinzexi_3`（缺 1）

```
['touch_drag5', 'touch_drag6', 'touch_drag7']
```

## 下一步

1. **优先补这 14 个模型的 motion 导出**：动作在 AssetBundle 里应该存在，只是没被导出。
2. 补完后重跑：
   ```
   py -3 scripts/build_l2d_behavior.py --all --apply
   py -3 scripts/validate_l2d_behavior.py --all
   ```
   闸 2 的不合格数应从 14 降到 0。
3. 若某动作在资源里确实不存在（真源数据陈旧），在 `l2d_behavior` 里标记
   `missingInAsset: true`，页面据此**禁用该区**（不静默无反应）。

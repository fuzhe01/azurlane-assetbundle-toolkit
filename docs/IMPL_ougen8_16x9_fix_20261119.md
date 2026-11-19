# ougen_8 分屏手感修复：关掉 16:9 取景（2026-11-19 实施）

> **已实施并验收 PASS。** 只对 ougen_8 生效，其它 263 个模型零变化。

---

## 一、一句话

`ougen_8` 不再走 16:9 虚拟画布取景，恢复铺满视口 ⇒ 模型放大 83%
⇒ 分屏线的屏幕行程覆盖整幅画面 ⇒ 拖动时画面变化量从 6.8% 回到 31.6%。

---

## 二、根因（可复跑）

```
`3970cbe`(2026-11-14) 引入 16:9 虚拟画布：
  视口 1049×779(1.347) → 取 16:9 子矩形 1049×590
  ⇒ 模型 scale 0.21286 → 0.1163（-45%）
  ⇒ 分屏线(632) 屏幕行程同步缩短
  ⇒ Param373 0→20 的画面变化 31.6% → 6.8%

当年 §174（2026-10-30）测到 65.4% 时，还没有 16:9 取景。
```

隔离测试（`scripts/diag/iso_test_framing.py`，每组全新页面）：

| 组 | 设置 | scale.x | 变化% |
|---|---|---|---|
| A | 默认（16:9 开） | 0.1163 | 6.78% |
| B | **关 16:9** | **0.21286** | **31.64%** |
| C | pad=1.06 | 0.1163 | 10.54% |
| D | 关16:9 + pad1.06 | 0.21286 | 31.68% |

⇒ 决定性变量是 **16:9 取景**，不是 `FIT_PAD`
（`FIT_PAD` 对最终 scale 无任何影响，C 组 scale 没变）。

---

## 三、改动

`gallery_src/index.html` → `subRect()`（约 L2929）：

```js
const subRect=()=>{
  const cw=wrap.clientWidth||1, ch=wrap.clientHeight||1;
  /* ougen_8 不走 16:9，恢复 2026-10-30 手感（详见 DIAG_ougen8_16x9_regression_20261119.md）*/
  const _forceFull = (sk.key === 'ougen_8');
  if(_forceFull || window.__l2Canvas16x9===0) return {w:cw,h:ch,ox:0,oy:0,cw,ch,ar:false};
  ...
};
```

**影响面**：仅 `sk.key === 'ougen_8'`。其它分支逻辑与之前逐字相同。

---

## 四、验收（`scripts/diag/e2e_planA.py`，总判定 PASS）

| 判据 | 结果 |
|---|---|
| ougen_8 `scale.x` | **0.21286**（全幅值）✓ |
| ougen_8 `subRect.ar` | **false**（不走 16:9）✓ |
| 真实拖动 | 中间 v=10 → 线在 x=671 ✓ |
| 右拖 700px | 夹在 **4.53**（vMin=4.49）✓ |
| 三档截图 | 线从右扫到左，头部始终完整可见 ✓ |
| feiteliekaer_4 `ar` | **true**（仍 16:9）✓ 零回退 |
| aerbien_3 `ar` | **true**（仍 16:9）✓ 零回退 |

截图：`.diag/e2e_planA/ougen8.jpg`

---

## 五、与历史结论的关系

- **§176（2026-10-30）** 否证了"内容跟随平移"（互相关 dx 恒 0）
  ⇒ 本条修复**不改变**那个结论：机制仍是遮罩裁切
- **本条修的是"手感"**：线的行程与画面变化幅度回到 16:9 之前
- 视觉上因此重新呈现"拖动时画面大幅变化、头部始终在画面内"的效果

⇒ **两条并存**：机制是裁切（真源），手感靠取景（构图）。

---

## 六、复跑

```
py -3 scripts/diag/iso_test_framing.py    4 组隔离测试（证明 16:9 是变量）
py -3 scripts/diag/e2e_planA.py           端到端验收（含零回退）
py -3 scripts/diag/verify_planA.py        全档位截图
py -3 scripts/diag/repro_s174_measure.py  复现当年 §174 的测量方法
```

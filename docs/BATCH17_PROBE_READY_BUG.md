# D33/批17 探针的"没进视图"通病（2026-12-10）

## 决定性发现
verify_stopdrag.py L100-105 的就绪逻辑：
```
for _ in range(70):
    if ev("__l2ModelRef() 有 coreModel"): break
```
**只等模型对象，从不切 live2d tab**。

但 `__l2Rows`（L14464）、`__l2StopDragApplied`（L17933）、`__l2DragState`（L17845）
全都在 renderLive2D 里定义 ⇒ 不切 tab 就 undefined/空。

⇒ 脚本报 `{"total":0,"type14":0}` / `no drag row` 不是"模型没数据"，
  是**探针根本没进入定义这些出口的视图**。
⇒ 换 --model aerbien_3（数据里明明有 256 行 drag）仍然是 total=0，铁证。

## 这是本会话反复失败模式的又一实例
```
前面踩过：
- __l2ModelRef / __l2HudCollect 不切 tab 就 undefined（页内自检）
- golden_trace Page 类切 tab 后出口全 undefined
- 批17 7个出口 undefined 的多次误判

现在 verify_stopdrag.py 又是同一个病：
「探针没进视图 ⇒ 出口 undefined ⇒ 误判成产品缺陷/没数据」
```

## 正确的探针就绪判据（已在本会话多次验证）
```
1. 等 GALLERY object
2. 反复点 #mTabs 里 dataset.k==='live2d' 的 tab（不检查 dis）
3. 等 __l2play === 'function'（renderLive2D 真完成的标志）
   —— 不是等 __l2ApplyModel（它更早出现，是假就绪）
4. 再读 __l2Rows() / __l2DragState() 等出口
```

## 对批17 判据盘点的影响
```
之前标 INVALID_EVIDENCE 的 D33/D27 等：
- 部分是真缺阳性载荷（如 D33 stopDrag 行为没测）
- 部分是探针没进视图导致的假无数据（verify_stopdrag total=0）
⇒ 修复顺序：先修探针就绪（切 tab+等 __l2play），再重判哪些真的缺载荷
```

技能: 无新增（通病写入本文件，避免下个会话再被 total=0 骗）
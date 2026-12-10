# D18 语音点击统计版判据 PASS（2026-12-10）

> 复现：`py -3 scripts/diag/verify_d18_voice_stat.py`
> 复现条件：`{model: aerbien_3, draw: n/a, idleGroup: n/a, paramState: n/a}`

## 审核决定（audit-d18-voice）
边界29 单次失败定性为**测试局限**，不是产品缺陷：
- 理由更正：不是"坐标离开热区"（+29px 落点 x=940 仍在 imgStage 内，右边界1500）
- 真因：字幕走 audio 异步（loadedmetadata 或 1200ms 兜底），
  单次判据只等 300ms ⇒ 假阴性；同一 HEAD 连跑三轮，阳性/29 都在 ✅/❌ 抖动，30 恒 ✅
- 我的"不改产品代码"决定被审核判 **PASS**

## 统计版判据（每 case 5 次）

```
落点: x=911 y=469 right=1500（x+29=940 仍在元素内）

阳性      True 3/5  ← audio 异步时序抖动
边界29    True 5/5  ← 29px 确实触发
边界30    True 0/5  ← 30px 恒拒绝（开区间 <30 正确）
超时600ms True 0/5  ← 时间条件正确

判据：阳性/29 同分布 True，30/超时 恒 0
VERDICT: PASS
```

## D18 完整验证状态

```
✅ 主路径（Live2D __l2ClickRule）：6/6 PASS（CDP真实事件+载荷）
✅ 语音路径（静态立绘 imgStage）：统计版 PASS（阳性/29 True，30/超时 False）
```

## 方法论沉淀

```
单次 flaky 判据不能当"产品缺陷"证据 —— 要看分布。
阴性对照（边界30）三轮恒 False，才是判据有区分力的真正证据。
审判定性优先于我自己的直觉（我猜"离开热区"被审核用坐标数据否证）。
```

技能: 无新增（统计版判据写入本文件与 verify_d18_voice_stat.py）
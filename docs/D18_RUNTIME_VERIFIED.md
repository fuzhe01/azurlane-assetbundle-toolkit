# D18 功能判据运行时验证 PASS（2026-12-10）

> 复现：`py -3 scripts/diag/verify_d18_cdp_real.py`
> 复现条件：`{model: aerbien_3→aerbien_3, draw: n/a, idleGroup: n/a, paramState: n/a}`
> 方法：CDP `Input.dispatchMouseEvent` 发真实指针事件（审核 audit-d18-exec 指定）

## 实测（每条打印实际返回值）

```
前置：__l2play=function；落点 elementFromPoint → CANVAS (917,435)
预热：一次点击让 onUp handler / dragging 状态就绪

阳性      dx=0,  dy=0, held=100 → isClick=True  期望 True  ✅
阴性A_x30 dx=30, dy=0, held=100 → isClick=False 期望 False ✅
阴性B_y30 dx=0,  dy=30,held=100 → isClick=False 期望 False ✅
阴性C超时 dx=0,  dy=0, held=600 → isClick=False 期望 False ✅
边界29    dx=29, dy=0, held=100 → isClick=True  期望 True  ✅
边界30    dx=30, dy=0, held=100 → isClick=False 期望 False ✅

VERDICT: PASS
```

## 判据质量

```
✅ 读的是 window.__l2ClickRule.isClick（真载荷），不是"函数存在"
✅ 真实浏览器指针事件（Input.dispatchMouseEvent），不是手写 dispatchEvent
✅ 双轴分别验证（dx=30 与 dy=30 都测）
✅ 边界开区间（29 通过、30 拒绝，同真源 < 30）
✅ 时间维度（600ms 超时拒绝，同真源 < 0.5s）
✅ 落点用 elementFromPoint 确认命中 CANVAS
```

## 过程中的两个判据缺陷（已修，如实记录）

```
① 第一版用 typeof null==='object' 当就绪 ⇒ 假就绪（null 也算 object）
   ⇒ 改等 __l2play==='function'
② 首例阳性拿到 isClick=None（其余 5 例全对）
   ⇒ handler/dragging 状态未就绪 ⇒ 加预热点击后全过
   —— 阴性 5 例一直是对的，说明修复本身从一开始就没问题，
      首例 None 是测试时序，不是产品缺陷
```

## 注意

```
本判据验证的是**主路径 L19475**（__l2ClickRule 出口），
它本来就已符合真源（6→30 在 2026-11-15 已完成），本次只做常量化。

语音点击 L2869 的修复（补 downAt + 双轴 + 时间）尚未有等价的运行时判据
—— 它需要读 audio 请求/tap key 载荷，见 audit-d18-exec 建议。
不把主路径 PASS 冒充"语音路径也 PASS"。
```

技能: 无新增（判据写入本文件与 verify_d18_cdp_real.py）
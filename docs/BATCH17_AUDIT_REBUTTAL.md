# 批17 审核结论的反证：定义域进入了，出口仍 undefined（2026-12-10）

## 审核员结论（audit-b17-rootcause，PASS）
> 7 个出口 undefined 是因为「默认页面不进入 renderLive2D 渲染分支」，
> 测试探针先打开皮肤并切 Live2D 页签、等 `__l2play` 可用后再判定即可。

## 我的反证（probe_batch17_correct_path.py）

按审核员指定的路径严格执行：
```
URL ?ship=aerbien_3 → 反复点 live2d tab 11 次 → __l2ApplyModel 就绪 True
⇒ renderLive2D 确实执行了（定义域已进入）
⇒ __l2play === 'function'  ← 审核员说的"就绪标志"成立
```

但在此条件下逐项读出口：
```
__l2play                  function   ✅ 定义域确实进了
__l2ClickCdState          undefined  ❌
__l2ApplyDownTarget       undefined  ❌
__l2TJBridge              undefined  ❌
__l2Type3HoldTest         undefined  ❌
__l2T3Dbg                 undefined  ❌
__l2ApplyStopDrag         undefined  ❌
__l2ActionListState       undefined  ❌
```

## 结论

```
审核员 PASS 的**最终定性是错的**：
  它说「定义域未进入 ⇒ 等 __l2play 即可」
  实测定义域进入了（__l2play=function），出口仍 undefined。

✅ 审核员对的部分：不是"8个真缺失"（这些是诊断出口，产品代码不读）
❌ 审核员错的部分：用"定义域未进入"解释 undefined —— 已被反证

⇒ 真正原因仍未查明（第三次）：
   这些出口在 renderLive2D 内部，但即使 renderLive2D 执行到 __l2play，
   它们也没被赋值。
   可能是：被某个更外层的 try 块跳过 / 在某个特定分支后才注册 /
           出口定义代码本身在死路径上
```

## 下一步（必须重新审核这个反证）

```
把这份反证交给新的审核子代理：
「定义域已进入但出口仍 undefined，请独立判断真正原因」
不可再用"等 __l2play"解释 —— 已实测反证。

正确方法只剩：在定义行（L12427/L12502/L12597/L12696/L17902）下断点，
看真页面执行时到底走不走这些行。这是修改步骤，需先审核批准。
```

技能: 无新增（审核结论被反证的过程写入本文件，避免下个会话重蹈）
<!-- 为什么 change 通道不在本轮修 | 原第 164-195 行 | 2026-11-08 外迁 -->

### 为什么不在本轮修（决策记录）

```
试过三次，每次都让 WF-16 变红：
  S583 修 execL 接口（改走 __l2ParamExecPut）
  S584 修 mode===1 基准（渲染值 → 目标值）
  S586 把通道 1 移出 if(idleSet.has(g))
⇒ 修完后 change 真的开始写入 ⇒ `ButtHeart1` 被 mode=2 绝对写**立即置 12**
⇒ 抹掉曲线原本 0→12 的平滑渐显 ⇒ opacity 恒 0（心形看不见）
⇒ **WF-16 第 4/9/15 步由绿转红**

架构级根因：
  真源（live2ddrag.lua:573/957/803 三值 + 每帧追踪）
      parameterTargetValue（目标）
      parameterValue（渲染）
      parameterStartValue（起点）
      每帧 CustomSmoothValue 让渲染值**渐近**目标值，
      速度由 **per-drag 行自己的** smooth / smoothRevert 控制
  产品 paramExec：
      put 入队 → commit 里 `setParameterValue(pid, v)` **每帧覆盖渲染值**
      ⇒ 只有"渲染值"一层，**没有目标/起点/平滑追踪**
  ⇒ 任何"写目标后让平滑接管"的真源行为，在当前架构下**都会抹掉曲线**

⇒ 结论：`execL` 缺陷只是**让这个架构缺口显形**，不是根因。
⇒ 补平滑层会影响**所有**参数的写入路径（2505 行 vs 42 行的收益/风险严重不对称），
   且必须 per-param 配置 ⇒ 确认为**独立架构任务**，不在本轮范围。

⇒ 本轮处置：`git checkout HEAD` 完全回退，保留 19 步绿基线。
   验证：WF-16 18/19（只有第 4 步红，连跑 3 次 **3/3 全绿** ⇒ 判偶发）。
```



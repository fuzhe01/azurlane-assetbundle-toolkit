# A3 基线可复现性攻关记录（2026-11-04）

## 目标

做一份「同一代码跑两次结果完全一致」的快照，作为回归基线。

**为什么这是地基**：今天 3 次回归（丝袜联动错接、判定区 44→10、T3 连带副作用）
全部因为「改完没有基线，不知道坏没坏」。

## 攻关历程（6 轮，每轮都被数据否证）

### 轮 1：同会话逐动作组重播

```
现象：PASS 4 / FAIL 102，参数差异 55 个（第 3~4 位小数）
```

### 轮 2：发现 `_currentTime` 读错对象

```javascript
// 我读的
e._motion._currentTime   // ← 恒为 0

// 真相（vendor 真源）
_currentTime 属于 **CubismBreath（呼吸层）**，不是 motion
```

⇒ 我白等满超时，实际停在动作第 0 帧。

### 轮 3：找到 `queueManager._userTimeSeconds`

```javascript
// 实测（gate_motion_time_probe.py）
motionManager 的 keys 里**没有任何 time 字段**
queueManager 的 keys = ["_userTimeSeconds","_eventCustomData","_motions","_eventCallBack"]
队列项有 getStartTime()/getEndTime()/getStateTime()
```

但 `_userTimeSeconds` **恒为 0**（它是模块内部计数，只在 `doUpdateMotion` 里由 deltaTime 累加）。

### 轮 4：真源是 `_stateTimeSeconds`

```javascript
// 页面自己的进度条就是这么算的（index.html `_timingOf`）
elapsed = e._stateTimeSeconds - e._startTimeSeconds
```

⇒ 终于读到 `ct=1.734`。

### 轮 5：同会话重播残留

```
第1/2/3 次一致，第4/5 次才差（d650 0.187→0.175）
⇒ 同一会话反复 startMotion 会累积状态（动作混合权重、partOpacity、mask 上下文）
```

**修法：一个 (模型, 动作组) = 一个全新会话 = 只播一次 = 只冻结一次。**
⇒ 差异 55 → 4。

### 轮 6：轮询等待导致的帧不对齐

```
ct = 2 vs 2.017（差 0.017s ≈ 1 帧 @60fps）
⇒ 动作曲线值全不同 ⇒ 一切都不一致
```

**修法：不能「等到差不多」，必须精确设帧。**

```javascript
e._stateTimeSeconds = e._startTimeSeconds + 目标时间
```

⇒ 单组测试 **0 差异**（drawOps 0 / Part 0 / params 0）。

## 仍在攻关：全量跨会话仍有残留

```
complete: ✅ 0
effect:   🔴 差异较大（d393 0.25→1）
home:     🔴 7~16 个
idle:     🔴 4~13 个
```

**为什么单组测试 0、全量测试又不一致？** 这是当前正在用 `gate_layer_isolation.py`
逐层隔离的问题（每层单独关闭，量化影响，不再盲试）。

## 已排除的假设（不要重走）

| 假设 | 否证依据 |
|---|---|
| `_currentTime` 是 motion 进度 | 它是 `CubismBreath` 的字段，恒 0 |
| `motionManager` 上有 userTime | 实测 keys 里没有 |
| `_userTimeSeconds` 是真实时钟 | 恒 0，只是内部计数 |
| 固定等待时长就够 | 差 1 帧，动作曲线值全不同 |
| 同会话重播可靠 | 第 4/5 次开始漂移 |
| 关呼吸就够 | 仍有 25 个物理参数差异 |
| 关物理就够 | 关掉后差异**变大**（129 个）⇒ 关法可能有误，待逐层隔离确认 |
| 阴性对照在同一冻结态读 N 次 | 那只证明「读数稳定」，不证明「重放稳定」⇒ **必须跨会话** |

## 方法论收获（写进 R4）

1. **阴性对照必须跨会话** —— 同进程重复读只能证明读数稳定
2. **不能「等到差不多」** —— 帧级精度必须精确设值
3. **每层单独隔离，不盲试** —— 我 4 轮都在「猜某层关掉」，结果有的层关掉反而更糟
4. **关闭方法名必须验证** —— `physics.evaluate` 是否真的是方法名？
5. **判据要看「层影响」而非「总差异」** —— 只报总差异数无法定位归因

## 本轮踩的技术坑（探针层）

| 坑 | 后果 |
|---|---|
| PowerShell heredoc 写 Python | 引号嵌套必然炸；改用独立 patch 脚本 |
| `f"...{len(...)}"` 里带中文全角冒号 | py 3.15 报「'(' was never closed」；改用 `%` 格式化 |
| 三元表达式跨行写 | 括号不匹配；改用显式 if/else |
| `ast.parse` 前没删旧行 | 补丁残留 `else:` 导致语法错 |

**结论：所有代码修补都必须「写独立 patch 脚本 + ast 校验」**，不要在一次 pwsh 里拼多行 Python。

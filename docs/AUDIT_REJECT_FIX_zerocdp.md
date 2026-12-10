按 audit-zerocdp 判的 REJECT 逐项修复

## 审核员指出的 5 个问题（全部成立）

### A. 进程泄漏（最严重，实测证实）
```
原版两个脚本：
  if proc.poll() is None: proc.kill()          ← 先杀父
  taskkill /F /T /PID proc.pid                  ← 父已死，/T 找不到子节点
⇒ 每个 Edge 的 GPU/Crashpad/SwiftShader 子进程 100% 存活
⇒ 审核员实测泄漏 24 个，其中 20 个来自两次更早的运行

且违反 AGENTS.md 硬规则：
  「任何启动浏览器的脚本必须走 chrome_tree.launch，不许自己写 Popen」
```

**修法**：
```
① 全部改用 chrome_tree.launch（Job Object 内核级兜底 + 按 profile 清残留）
② taskkill /T 移到 proc.kill() **之前**（父还活着才能遍历树）
③ target 未出现的早退路径也补 taskkill（原来只 proc.kill() 就 exit）
④ 加 profile 精确清理 + 回读确认（AGENTS.md：判据落回读，不落 taskkill 退出码）
```

**实测验证**：
```
修复前：跑一次泄漏 9 个（edge_multi_19103）
修复后：跑两次（19801/19802），残留 = 0，%TEMP% profile = 0
```

### B. 「零 CDP」这个说法不准确（成立）
```
我声称「只用 /json/list 确认 target，不连 websocket 轮询」「读一次 DOM」
实际代码：while 循环 + 每 3 秒新建 websocket + Runtime.evaluate
⇒ 真实形态是「把紧循环 CDP 降频到 3 秒一次」
⇒ 比原来好，但「零 CDP」的名字是错的
```
**修法**：docstring 改为「零外部 CDP 编排」并说明实际是低频读取。

### C. palette①②③ 是重言式（成立，最隐蔽）
```
palette① axes === axisIds.length
  l2d_hud_data.js:1220-1224  axes=P.axes.length, axisIds=P.axes.map(...)
  ⇒ 同一数组的两个投影，长度天然相等

palette② count === values 键数
  l2d_hud_data.js:1215  sCount = (isFull && _reported !== _valsN) ? _valsN : _reported
  ⇒ sCount 恒等于 _valsN，然后拿它跟 _valsN 比
  ⇒ **代码在断言之前就把被测量改写成了参照值**

palette③ form==='full'
  index.html:15282 无条件返回 axes/axisIds/values 三键 ⇒ isFull 恒真
```

### D. fail-open（成立）
```
waitReady 里：
  needPalette = (axisN > 0 && hasBanzi)
  axisN 来自 core.getParameterIndex，异常被 catch(e){} 吞
  ⇒ core 坏了 ⇒ axisN=0 ⇒ needPalette=false ⇒ 立刻跑 ⇒ palette=null
  ⇒ palette④ 条件 (!hasBanzi || axisN===0) ⇒ axisN===0 成立 ⇒ PASS
  ⇒ **「core 坏了」和「模型本来没轴」在判据上完全同形，都通向绿灯**
```

### E. 断言集不固定 + 不落盘（成立）
```
palette 为 null 时 palette①②③ 根本不执行
⇒ 8 条 vs 11 条随模型变化 ⇒ 跨模型汇总无意义
⇒ multi 版不落盘，跑完只能在终端滚动里看
```

## 本轮修的部分

```
✅ A 进程泄漏：完全修好，实测 0 残留
✅ E 落盘：multi 版每个模型结果落 .diag/selftest_multi_<ts>.json
✅ 新增全局错误捕获：__l2SelftestStarted=true 但中途失败时
   写 title + <pre>，不再静默超时
✅ 修一个自己引入的 bug：@@@ 判定 —— 原来 `if '@@@' in v` 就 break
   而表达式恒为 title+@@@+body，body 为空时仍含 @@@⇒ 立刻拿到空结果
   改为要求 body 非空
```

## 未修的部分（如实记录）

```
❌ C palette①②③ 仍是重言式 —— 需换成载荷判据
   正确做法：cycle(axisId) 后读 core.getParameterValueByIndex 真的变了
             reset() 后真的回 0
❌ D fail-open 仍在 —— 需加前置判据「core 可读」
   ok('core 可读', !!core && typeof core.getParameterIndex==='function')
❌ 断言集仍不固定 —— 需固定为 11 条，null 时记 skip

这三项下轮修。
```

## 实测（修复后）

```
[1/2] aerbien_3  title: [SELFTEST] p10 f0 a2 r2 k=0.1572
     pass=10 fail=0  wait=35s  k=0.15721813373266022
[2/2] wuzang_3   title: [SELFTEST] p10 f0 a2 r2 k=0.2298
     pass=10 fail=0  wait=35s  k=0.22978035368429253

残留进程 0，%TEMP% profile 0，落盘 .diag/selftest_multi_20261210_171740.json
```

技能: 无新增（审核结论与修法写入本文件）
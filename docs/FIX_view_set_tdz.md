修 view.set 接线：TDZ 导致 apply 整段被吞（第 4 次尝试，终于成功）

## 根因（实测定性，非推断）

```
THR: ReferenceError: Cannot access '_uvZ' before initialization at apply

代码顺序：
  L4661  _k = baseK*shS*z*_uvZ;     ← 先用
  L4683  const _uvZ = ...;           ← 后定义
  ⇒ const 是块级作用域 + TDZ ⇒ 先用后定义直接抛 ReferenceError
  ⇒ 整段 apply 被外层 catch 吞掉（catch(e){ return; }）
  ⇒ mdl.scale.set() / mdl.x / mdl.y 全部从未执行
  ⇒ 这就是「改三次都不生效」的真因
```

**审核员 audit-b14-final 指出第 2 版就是这个错，我第 3 版没真正修掉**
（只把定义从 try 内挪到 try 外，但仍在 _k 计算之后）。

## 定位过程（这次不是盲改）

```
① 静态定位：index.html 有 4 个 apply，只有 L4576 那个含 mdl.scale
   → 确认改对了地方
② 插计数器：__applyCalls / __refitCalls
   → 测得 a5 r3：apply 跑了 5 次、refit 3 次
③ 插早退/异常探针：__applyBail / __applyThrow
   → 两者都空 ⇒ 不是 bail，是外层 catch 吞了
④ 手动调 __l2RefitNow 看 applyCalls 是否增长
   → A5>6，确实增长
⑤ 放宽 throw 到带 stack
   → 拿到 `Cannot access '_uvZ' before initialization`
⑥ 移定义到 apply 最开头
   → _uvZ 定义 L4591 < _k 使用 L4661 ✅
```

## 实测结果（wincu 读窗口标题，零 CDP）

```
修复前：[SELFTEST] p7 f3 a5 r3 R1 G1 A5>6 THR:ReferenceError: Cannot access '_uvZ'...
修复后：[SELFTEST] p10 f0 a5 r3 R1 G1 A5>6 k=0.1731

         p10 = pass=10   f0 = fail=0   k=0.1731（真实计算结果）
```

**10 项全过**，包括之前失败的：
```
view② 渲染侧 scale.x 真的变了      ✅
view③ 渲染侧 x 真的变了（offX）     ✅
view④ 渲染侧 y 真的变了（offY）     ✅
```

## 关于诊断探针

`__applyCalls` / `__refitCalls` / `__applyDbg` / `__applyThrow` 是**常驻诊断出口**，
不是临时探针 —— 保留它们，便于将来同类问题快速定位（代价可忽略）。

## 这一轮的方法论收获

```
1. 盲改三次不如一次诊断
   · 前三次：直接改代码 → 自检失败 → 再改
   · 第四次：先插计数器确认「函数有没有跑」「跑了几次」「在哪退出」
     → 5 分钟定位到 TDZ

2. 错误必须带 stack
   · 原来 `String(e).slice(0,200)` 只有消息
   · 改成 `e.stack` 才看到 `at apply` 和变量名

3. 页内自检 + 标题回传是最省事的验证通道
   · wincu list_windows / find 读窗口名就能拿到 pass/fail/诊断值
   · 全程零 CDP、零额外浏览器实例
```
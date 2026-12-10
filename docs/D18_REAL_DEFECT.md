# D18 真缺陷：点击/拖动阈值实际用 6px，不是真源的 30px（2026-12-10）

## 审核方向
`audit-b17-pivot` 判 **方向 B**：停止追诊断出口，转向功能判据；先补 D18。

## 决定性发现（只读 grep）

```
gallery_src/l2d_game_constants.js:
  L12  点击位移阈值：我们用 moved>=6，真源是 30px（D18）
  L86  ⚠️ 我们现状用 moved >= 6 ⇒ 拖 10px 就被判成拖动，点击不触发
  L88  const CLICK_RADIUS = 30;     ← 只定义了常量，没被消费

gallery_src/index.html（实际点击判定，全部硬编码 6）：
  L2869  if(Math.abs(e.clientX-px)>6||Math.abs(e.clientY-py)>6) return;
  L19377 if(moved>=6) vm.touch();
  L19391 if(moved<6 && window.__l2Type13Reach!==false){
  L19409 if(moved>=6) vm.touch();
  L19416 if(wasPan){ if(moved>=6) vm.touch(); return; }
```

## 结论

```
D18 不是「已实现只缺判据」，而是**根本没实现**：
  · CLICK_RADIUS=30 是死常量（grep 全库只有定义，无消费点）
  · 真实判定散落 5 处硬编码 6
  · 后果：拖 10px 就被判成拖动 → 点击不触发（与真源 30px 行为不一致）

之前的 selftest 只断言 eq(C.CLICK_RADIUS, 30) —— 典型的「读状态标签」，
完全没有检查实际点击判定用的是哪个阈值，所以这个缺陷一直没暴露。
```

## 待修（修改步骤，需先审核）

```
① 把 5 处硬编码 6 改为引用 L2DGameConst.CLICK_RADIUS（=30）
   —— 逐处评估：L2869 是"点击确认"，L19377/19391/19409/19416 是拖拽判定，
      是否都该改成 30 需要逐字读上下文 + 对照真源 checkClickAction
② 补功能判据：
   阳性：moved=25px → 判为点击（触发动作）
   阴性：moved=35px → 判为拖动（不触发点击）
   消融：把 CLICK_RADIUS 改小 → 行为必须跟着变（区分力）
③ 不能只改常量定义 —— 那正是这次踩的坑
```

## 真源

```
live2ddrag.lua checkClickAction「位移 < 30px」
（l2d_game_constants.js L85 已记录行号，本次只读核实未直接打开 lua 逐字比对 ——
 修改前必须补这一步，符合"逐字读真源"铁律）
```

技能: 无新增（缺陷写入本文件，修改需先审核）
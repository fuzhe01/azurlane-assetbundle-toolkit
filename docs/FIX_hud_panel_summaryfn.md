修 l2d_hud_panel 的真实缺陷 + probe 过期断言（443 条断言全绿）

## 一、真实缺陷：summaryFn 缺类型检查（产品 bug，不是 probe 问题）

### 实锤
```
node scripts/diag/probes/l2d_hud_panel_selftest.js
  TypeError: summaryFn is not a function
      at section (gallery_src/l2d_hud_panel.js:120:24)
      at render (:585) → tick (:705) → toggle (:686)

前置断言已过（ok install 返回函数 / ok 全局入口已挂 / ok 默认未打开）
⇒ 是 render 阶段的真实缺陷
```

### 根因
```js
L117  if (summaryFn) {                    ← 只判真值
L120    sp.textContent = summaryFn();     ← 直接调用
      }
⇒ 传非函数真值（字符串/数字/对象）时抛 TypeError
⇒ 整个 render 崩 → tick 崩 → toggle 崩 → **HUD 面板打不开**
```

### 修法
```js
if (typeof summaryFn === 'function') {
  ...
  try { sp.textContent = summaryFn(); }
  catch (e) { sp.textContent = ''; }   // 摘要自身抛错也不该拖垮整个面板
}
```

## 二、probe 的 6 条过期断言（不是产品缺陷）

```
① 5 条「交互点投影」期望旧文案：
   判定区=25 个 / 可点=1 个 / NO_INSIDE / SCREENOF_TDZ / TouchDrag1=(583,439)
   实际产品输出：'交互点 0 个（来源：几何区投影，非采样）（tap.areas 为空）'
   ⇒ probe 的假数据里 tap.areas 为空 ⇒ 产品**正确**返回 0
   ⇒ 产品的降级文案已变，probe 没跟着改

② section 数量期望 12，实际 16（批 14 后加了 4 个）
```

### 修法（不删断言，改为断言当前契约）
```
① 5 条改为：
   has('交互点为 0 时说明原因', ts.text, 'tap.areas 为空')
   has('交互点来源标注', ts.text, '几何区投影')
   has('不静默：0 个必须带括号说明', ts.text, '0 个（')
   has('交互点计数存在', ts.text, '交互点')
   —— 关键点：断言「0 个时必须说明为什么是 0」，而不是静默显示 0

② section 数量改为**动态对比**：
   读 gallery_src/l2d_hud_panel.js 源码数 section() 调用，
   断言「渲染出的数量 === 源码定义数」⇒ 以后加 section 不会再假红
```

## 三、实测：6 个 selftest 全绿

```
l2d_game_constants_selftest      pass=55  fail=0
l2d_sim_selftest                 pass=39  fail=0
l2d_test_helpers_selftest        pass=51  fail=0
l2d_hud_data_selftest            pass=141 fail=0
l2d_hud_panel_selftest           pass=141 fail=0   ← 修复前崩在 TypeError
l2d_drag_types_selftest          pass=16  fail=0
                                ─────────────────
                                 合计 443 条，0 失败
```

## 四、批 13 自查

```
grep '\b802\b' gallery_src/*.js gallery_src/*.html
⇒ 唯一命中是 bgm.html:624 的 SVG 路径坐标（M-40 802 C 90 750 ...）
⇒ 与 Live2D 无关，批 13「硬编码 802→0」已完成
```

技能: 无新增（summaryFn 判据写入本文档；「typeof 检查而非真值检查」属通用 JS 判据，
    已在 docs/FIX_audit_final3.md 记录过一次，此处是同类第二例，暂不另立技能）
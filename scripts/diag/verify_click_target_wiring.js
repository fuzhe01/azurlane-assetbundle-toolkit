#!/usr/bin/env node
/**
 * verify_click_target_wiring.js — **静态**接线核对：onUp 分支真的用了这两个出口吗？
 *
 * ## 为什么需要静态脚本（2026-12-12）
 * 浏览器实测（`pizibao_2`）：该模型 29 个 HitAreas 里只有 4 个在 722×828 画布上有
 * 可见命中点；目标区几何宽 0.03 V 单位（canvas 半宽 16）⇒ 亚像素宽 ⇒ **用户点不到**。
 * 且同一模型两次跑几何差 3 倍、1px 细扫命中点 6452↔0 ⇒ 运行时几何不稳定。
 * ⇒ 「点得到」在这里**不可观测**，**不能**用真实点击证明 onUp 接线。
 * ⇒ 接线用**源码静态核对**：确认 onUp 的点击分支里确实调用了产品出口。
 *
 * ## 判据（逐条读源码，不靠正则瞎猜）
 * ① onUp 函数体内存在「点击写目标」分支
 * ② 该分支调用了 `_clickTargetRows(name)`
 * ③ 该分支调用了 `_clickTargetApply(row)`
 * ④ `_clickTargetApply` 内部调用了 `window.__l2ApplyDownTarget(row, true)`（**带 fromClick**）
 * ⑤ `window.__l2ApplyDownTarget` 的注册转发第二个参数（`(row,fromClick)=>_applyDownTarget(row,fromClick)`）
 * ⑥ `_applyDownTarget` 的早退条件含 `fromClick`（`!at0.down && !fromClick`）
 * ⑦ 过滤器排除 `kind==='drag'` 与 `dragable===true`
 *
 * 退出码：0 = 全部满足；1 = 有条不满足（逐条打印）
 */
'use strict';
const fs = require('fs');
const path = require('path');

const ROOT = path.resolve(__dirname, '..', '..');
const SRC = path.join(ROOT, 'gallery_src', 'index.html');
const s = fs.readFileSync(SRC, 'utf8');

/* 抽出 onUp 函数体（从 `const onUp=` 到下一个顶层 `const ` 定义） */
function sliceFunction(src, startRe) {
  const m = src.match(startRe);
  if (!m) return null;
  const start = m.index;
  /* 从 start 起找下一个缩进 4 的 `const ` 开头（函数体结束） */
  const rest = src.slice(start + m[0].length);
  const endM = rest.match(/\n {4}const /);
  const end = endM ? start + m[0].length + endM.index : src.length;
  return { text: src.slice(start, end), start, end };
}

const onUp = sliceFunction(s, /const onUp=/);
if (!onUp) { console.log('❌ 找不到 onUp'); process.exit(1); }

const checks = [];
const chk = (id, ok, detail) => checks.push({ id, ok, detail });

/* ① onUp 内有「点击写目标」分支 */
chk('① onUp 内有点击写目标分支',
    /_clickTargetRows|_clickTargetApply/.test(onUp.text),
    'onUp 长度 ' + onUp.text.length);

/* ② onUp 调用 _clickTargetRows */
chk('② onUp 调用 _clickTargetRows',
    /_clickTargetRows\s*\(/.test(onUp.text),
    (onUp.text.match(/_clickTargetRows[^;\n]*/g) || []).join(' | '));

/* ③ onUp 调用 _clickTargetApply */
chk('③ onUp 调用 _clickTargetApply',
    /_clickTargetApply\s*\(/.test(onUp.text),
    (onUp.text.match(/_clickTargetApply[^;\n]*/g) || []).join(' | '));

/* ④ _clickTargetApply 内部用 window.__l2ApplyDownTarget(row, true) —— 真调用，带 fromClick
   ⚠️ 实现里是经别名 `_api` 调的（`_api` 就是 `window.__l2ApplyDownTarget`），
   所以判据要接受两种写法：直接 `__l2ApplyDownTarget(row, true)` 或 `_api(row, true)`。
   ⚠️ **必须带第二个参数 true**：只调 `__l2ApplyDownTarget(row)` ⇒ fromClick=undefined
   ⇒ `_applyDownTarget` 走 `!at0.down` 早退 ⇒ 功能等于没接（2026-12-11 实测踩到）。 */
const cta = s.match(/const _clickTargetApply=\(row\)=>\{[\s\S]*?\n {4}\};/);
const ctaHasTrueCall = !!(cta && /(?:__l2ApplyDownTarget|_api)\s*\(\s*row\s*,\s*true\s*\)/.test(cta[0]));
const ctaHasNoArgCall = !!(cta && /(?:__l2ApplyDownTarget|_api)\s*\(\s*row\s*\)/.test(cta[0]));
chk('④ _clickTargetApply 调出口时带 fromClick=true',
    ctaHasTrueCall && !ctaHasNoArgCall,
    cta ? ('true 调用=' + ctaHasTrueCall + ' 无参调用=' + ctaHasNoArgCall +
           ' | ' + (cta[0].match(/(?:__l2ApplyDownTarget|_api)\s*\([^)]*\)/g) || []).join(' '))
        : '未找到 _clickTargetApply');

/* ⑤ 导出转发第二个参数 */
chk('⑤ __l2ApplyDownTarget 导出转发 fromClick',
    /__l2ApplyDownTarget=\(row,fromClick\)=>_applyDownTarget\(row,fromClick\)/.test(s),
    (s.match(/__l2ApplyDownTarget=[^\n]*/g) || []).join(' | '));

/* ⑥ 早退条件含 fromClick */
chk('⑥ _applyDownTarget 早退条件含 fromClick',
    /if\(!at0\.down && !fromClick\) return false;/.test(s),
    (s.match(/if\(!at0\.down[^\n]*/g) || []).join(' | '));

/* ⑦ 过滤器排除 drag 行 */
chk('⑦ 过滤器排除 kind=drag / dragable',
    /r\.kind!=='drag' && r\.dragable!==true/.test(s),
    (s.match(/r\.kind!=='drag'[^\n]*/g) || []).join(' | '));

/* ⑧ onUp 分支里有**独立**的接线计数器（只有 onUp 能写）
   ⚠️ `__l2ClickTargetN` 在 `_clickTargetApply` 里也自增 ⇒ 自检自己调出口时它也增
   ⇒ 不能用它证明「onUp 走通了」。`__l2OnUpClickTargetN` 只在 onUp 分支里自增。
   本项只证明**代码路径存在**（运行时不可观测 ⇒ 无法做行为断言，见文档 §5.2）。 */
chk('⑧ onUp 分支有独立接线计数器 __l2OnUpClickTargetN',
    /__l2OnUpClickTargetN/.test(onUp.text),
    (onUp.text.match(/__l2OnUpClickTargetN[^\n]*/g) || []).join(' | '));

/* ⑨ 接线计数器**只**出现在 onUp 里（不能被出口调用时顺带自增） */
const ctaN = s.match(/const _clickTargetApply=\(row\)=>\{[\s\S]*?\n {4}\};/);
chk('⑨ 接线计数器不在 _clickTargetApply 里（否则自检自调也会增）',
    !!(ctaN && !/__l2OnUpClickTargetN/.test(ctaN[0])),
    ctaN ? (ctaN[0].match(/__l2OnUpClickTargetN/g) || []).join(' ') : '未找到');

console.log('=== 点击写目标：静态接线核对 ===');
let bad = 0;
for (const c of checks) {
  console.log(`${c.ok ? '✅' : '❌'} ${c.id}`);
  if (c.detail) console.log('     ' + c.detail.slice(0, 160));
  if (!c.ok) bad++;
}
console.log(`\n${bad === 0 ? 'PASS：接线完整' : `FAIL：${bad} 条不满足`}`);
process.exit(bad === 0 ? 0 : 1);
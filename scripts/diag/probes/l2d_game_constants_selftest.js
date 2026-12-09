/**
 * l2d_game_constants_selftest.js — 常量与构图公式自测
 *
 * 判据（DoD 6.5：已知阳性 + 已知阴性）：
 *   ① 常量值与 SIREN 一致
 *   ② computeFraming 的三层嵌套公式正确
 *   ③ 半身像皮肤走特殊分支
 *   ④ stepSmooth 的 1.67× 拉伸正确（S8b 的核心）
 *   ⑤ 阴性：改一个输入，输出必须变
 *
 * 用法：node scripts/diag/probes/l2d_game_constants_selftest.js
 */
'use strict';

const path = require('path');
const C = require(path.join(__dirname, 'l2d_game_constants.js'));

let pass = 0, fail = 0;
function ok(n) { pass++; console.log('  ok   ' + n); }
function bad(n, d) { fail++; console.log('  FAIL ' + n + (d ? '  ' + d : '')); }
function eq(n, g, w) {
  const a = JSON.stringify(g), b = JSON.stringify(w);
  if (a === b) ok(n); else bad(n, 'got=' + a + ' want=' + b);
}
function near(n, g, w, eps) {
  eps = eps || 1e-6;
  if (typeof g === 'number' && Math.abs(g - w) <= eps) ok(n);
  else bad(n, 'got=' + g + ' want=' + w);
}

// ══════════ ① 常量与 SIREN 一致 ══════════
console.log('\n=== ① 常量（与 SIREN 源码逐条核对）===');
eq('S1 LIVE2D_UI_WIDTH', C.LIVE2D_UI_WIDTH, 1334);
eq('S2 LIVE2D_ROOT_SCALE', C.LIVE2D_ROOT_SCALE, 52);
eq('S3 MELLOW_FALLBACK_SHIFT_X', C.MELLOW_FALLBACK_SHIFT_X, 145);
eq('S3b MELLOW_FALLBACK_SHIFT_Y', C.MELLOW_FALLBACK_SHIFT_Y, 10);
eq('S4 HALF_BODY 名单', C.HALF_BODY_PAINTINGS,
   ['biaoqiang', 'z23', 'lafei', 'lingbo', 'mingshi', 'xuefeng']);
eq('HALF_BODY_OFFSET_Y', C.HALF_BODY_OFFSET_Y, 325);
eq('DRAG_REF_WIDTH', C.DRAG_REF_WIDTH, 1920);
eq('S5 CLICK_RADIUS', C.CLICK_RADIUS, 30);
eq('S6 CLICK_TIME', C.CLICK_TIME, 0.5);
eq('S7 CLICK_CONFIRM', C.CLICK_CONFIRM, 0.1);
eq('S8 VALUE_EPS', C.VALUE_EPS, 0.05);
near('S8b SMOOTH_RATE', C.SMOOTH_RATE, 0.6);
eq('S8c RELATION_EPS', C.RELATION_EPS, 0.01);

// ══════════ ② computeFraming 基础 ══════════
console.log('\n=== ② computeFraming（三层嵌套公式）===');
{
  // 典型场景：1600x900 视口，ppu=1000，模型画布 2048x2048，无 shift
  const r = C.computeFraming({
    viewW: 1600, viewH: 900,
    pixelsPerUnit: 1000,
    internalW: 2048, internalH: 2048,
    l2dOffset: [0, 0, 0, 52],
    l2dShift: null,
    painting: 'some_ship',
  });

  // pxPerPt = 1000 / 52
  near('pxPerPt = ppu/rootScale', r.pxPerPt, 1000 / 52, 1e-9);
  // scale = 1600 / (1334 * pxPerPt)
  const expectScale = 1600 / (1334 * (1000 / 52));
  near('scale = viewW/(1334*pxPerPt)', r.scale, expectScale, 1e-9);
  eq('非半身像', r.isHalfBody, false);
  near('shiftX（无 shift 表）', r.shiftX, 0, 1e-9);
  near('shiftY（无 shift 表 = -10）', r.shiftY, -10, 1e-9);
  near('dragScale = 1920/viewW', r.dragScale, 1920 / 1600, 1e-9);

  // 阴性：改 viewW，scale 必须变
  const r2 = C.computeFraming({
    viewW: 800, viewH: 900,
    pixelsPerUnit: 1000,
    internalW: 2048, internalH: 2048,
    l2dOffset: [0, 0, 0, 52],
    painting: 'some_ship',
  });
  eq('阴性: 改 viewW ⇒ scale 变', r2.scale !== r.scale, true);
  near('  且 scale 减半', r2.scale / r.scale, 0.5, 1e-9);
}

// ══════════ ③ shift 表：两种模式 + [0,0] 守卫 ══════════
console.log('\n=== ③ shift 表（2026-12-09 审核修的双扣减坑）===');
{
  /* ═══ 方式 B（原始真源口径）═══ */
  const rB = C.computeFraming({
    viewW: 1600, viewH: 900, pixelsPerUnit: 1000,
    internalW: 2048, internalH: 2048, l2dOffset: [0, 0, 0, 52],
    l2dShift: [200, 100, 0, 1],
    painting: 'some_ship',
  });
  eq('方式B mode', rB.mode, 'raw');
  near('方式B shiftX = 200-145 = 55', rB.shiftX, 55, 1e-9);
  near('方式B shiftY = 100-10 = 90', rB.shiftY, 90, 1e-9);

  /* ═══ ★ 关键：l2dShift=[0,0] 必须判定为"有表" ═══
     第一版守卫 `(shift[0] || shift[1])` 把 [0,0] 误判成"无表"
     ⇒ 180/2715 个模型 shiftX 少减 145（x 偏 173.91px）
     真源 SIREN camera.js:63 判的是 `if (ctx.mainuiShift)`（存在与否） */
  const rB0 = C.computeFraming({
    viewW: 1600, viewH: 900, pixelsPerUnit: 1000,
    internalW: 2048, internalH: 2048, l2dOffset: [0, 0, 0, 52],
    l2dShift: [0, 0, 0, 1],              // ← 合法但全零
    painting: 'some_ship',
  });
  near('★ l2dShift=[0,0] ⇒ shiftX = -145（有表！）', rB0.shiftX, -145, 1e-9);
  near('★ l2dShift=[0,0] ⇒ shiftY = -10', rB0.shiftY, -10, 1e-9);

  /* ═══ 方式 A（产物口径 dx/dy，已减过 145/10）═══ */
  const rA = C.computeFraming({
    viewW: 1600, viewH: 900, pixelsPerUnit: 1000,
    internalW: 2048, internalH: 2048, l2dOffset: [0, 0, 0, 52],
    dx: 45.4, dy: -10,                   // ← ship_l2d_shift.json 的 by_model.dx/dy
    painting: 'some_ship',
  });
  eq('方式A mode', rA.mode, 'delta');
  near('方式A shiftX = dx = 45.4（不再减 145）', rA.shiftX, 45.4, 1e-9);
  near('方式A shiftY = dy = -10', rA.shiftY, -10, 1e-9);

  /* ═══ 方式 A 与方式 B 对同一皮肤的等价性 ═══
     l2d_shift=[190.4, 0]  ⇒ dx = 190.4-145 = 45.4（build_l2d_shift.py 的算法） */
  const rB2 = C.computeFraming({
    viewW: 1600, viewH: 900, pixelsPerUnit: 1000,
    internalW: 2048, internalH: 2048, l2dOffset: [0, 0, 0, 52],
    l2dShift: [190.4, 0, 0, 1],
    painting: 'some_ship',
  });
  near('★ 方式B(l2d_shift=190.4) shiftX', rB2.shiftX, 45.4, 1e-6);
  near('★ 与方式A(dx=45.4) 一致', rB2.shiftX, rA.shiftX, 1e-6);
  near('★ x 坐标也一致', rB2.x, rA.x, 1e-6);

  /* ═══ 阴性：方式 A 优先（两者都给时用 dx/dy）═══ */
  const rBoth = C.computeFraming({
    viewW: 1600, viewH: 900, pixelsPerUnit: 1000,
    internalW: 2048, internalH: 2048, l2dOffset: [0, 0, 0, 52],
    dx: 45.4, dy: -10,
    l2dShift: [200, 100, 0, 1],           // ← 与 dx/dy 不一致
    painting: 'some_ship',
  });
  eq('阴性: 两者都给时 mode=delta', rBoth.mode, 'delta');
  near('阴性: 用 dx 不用 l2dShift', rBoth.shiftX, 45.4, 1e-9);
}

// ══════════ ④ 半身像皮肤 ══════════
console.log('\n=== ④ 半身像皮肤（S4）===');
{
  // lafei 在半身名单里
  const r = C.computeFraming({
    viewW: 1600, viewH: 900, pixelsPerUnit: 1000,
    internalW: 2048, internalH: 2048, l2dOffset: [0, 0, 0, 52],
    l2dShift: [200, 100, 0, 1],
    painting: 'lafei',
  });
  eq('lafei 是半身像', r.isHalfBody, true);
  // shiftY = -10 - (1334*900/1600)/2 + 325
  const viewHpt = 1334 * 900 / 1600;
  const expectY = -10 - viewHpt / 2 + 325;
  near('半身公式 shiftY', r.shiftY, expectY, 1e-9);

  // lafei_2 也应命中（去掉 _数字 后缀后是 lafei）
  const r2 = C.computeFraming({
    viewW: 1600, viewH: 900, pixelsPerUnit: 1000,
    internalW: 2048, internalH: 2048, l2dOffset: [0, 0, 0, 52],
    painting: 'lafei_2',
  });
  eq('lafei_2 也命中（去后缀）', r2.isHalfBody, true);

  // 阴性：非名单皮肤不走半身公式
  const r3 = C.computeFraming({
    viewW: 1600, viewH: 900, pixelsPerUnit: 1000,
    internalW: 2048, internalH: 2048, l2dOffset: [0, 0, 0, 52],
    l2dShift: [200, 100, 0, 1],
    painting: 'ankeleiqi_3',
  });
  eq('阴性: ankele iqi_3 不是半身', r3.isHalfBody, false);
  near('  走普通 shiftY', r3.shiftY, 90, 1e-9);
}

// ══════════ ⑤ stepSmooth 的 1.67× 拉伸（S8b 核心）══════════
console.log('\n=== ⑤ stepSmooth（S8b: 1.67× 拉伸）===');
{
  // smoothTime = 0.1s，从 0 到 1
  const st = { start: 0, target: 1, progress: 0, smoothTime: 0.1, value: 0 };
  const dt = 1 / 60;

  // 走 6 帧 = 0.1s，进度应是 0.6*0.1 = 0.06（不是 0.1）
  let v = 0, frames = 0;
  for (let i = 0; i < 6; i++) {
    const r = C.stepSmooth(st, dt);
    v = r.value;
    frames++;
    if (r.done) break;
  }
  near('走 0.1s 后进度 = 0.6*0.1 = 0.06', st.progress, 0.06, 1e-6);
  near('  值 = 0.06/0.1 = 0.6', v, 0.6, 1e-6);
  eq('  还没到位', frames, 6);

  /* ═══ 2026-12-09 审核发现的 bug：stepSmooth 必须回写 st.value ═══
     第一版只 return 不写回 ⇒ 连调 4 帧 st.value 恒为 0，返回值却从 0.5 走到 2.0
     真源 live2ddrag.lua:821 比的是 slot0.parameterValue（每帧更新的当前值）
     ⇒ 不回写等价于"拿初始值比死区" */
  near('★ st.value 已回写（= 返回值 0.6）', st.value, 0.6, 1e-6);
  eq('★ st.value 与返回值一致', st.value === v, true);

  // 继续走到 0.1667s（约 10 帧）应到位
  let done = false, total = 6;
  while (!done && total < 30) {
    const r = C.stepSmooth(st, dt);
    done = r.done;
    total++;
  }
  near('总帧数 ≈ 0.1667/dt = 10 帧', total, 10, 1.2);
  eq('  到位', done, true);
  near('  最终值 = target', C.stepSmooth(st, dt).value, 1, 1e-9);
  near('★ 到位后 st.value 也是 target', st.value, 1, 1e-9);

  // 阴性：smoothTime 翻倍 ⇒ 帧数翻倍
  const st2 = { start: 0, target: 1, progress: 0, smoothTime: 0.2, value: 0 };
  let n2 = 0, d2 = false;
  while (!d2 && n2 < 60) { d2 = C.stepSmooth(st2, dt).done; n2++; }
  near('阴性: smoothTime=0.2 ⇒ 约 20 帧', n2, 20, 2);
}

// ══════════ ⑥ stepSmooth 的死区（S8）══════════
console.log('\n=== ⑥ stepSmooth 死区（S8 VALUE_EPS=0.05）===');
{
  // 差 0.04 < 0.05 ⇒ 直接贴合
  const st = { start: 0.96, target: 1, progress: 0, smoothTime: 0.1, value: 0.96 };
  const r = C.stepSmooth(st, 1 / 60);
  eq('差 0.04 < 0.05 ⇒ 立即到位', r.done, true);
  near('  值直接 = target', r.value, 1, 1e-9);

  // 差 0.06 > 0.05 ⇒ 走平滑
  const st2 = { start: 0.94, target: 1, progress: 0, smoothTime: 0.1, value: 0.94 };
  const r2 = C.stepSmooth(st2, 1 / 60);
  eq('差 0.06 > 0.05 ⇒ 走平滑', r2.done, false);
  eq('  值介于 start 与 target 之间', r2.value > 0.94 && r2.value < 1, true);

  // 阴性：smoothTime=0 ⇒ 立即到位
  const st3 = { start: 0, target: 1, progress: 0, smoothTime: 0, value: 0 };
  const r3 = C.stepSmooth(st3, 1 / 60);
  eq('阴性: smoothTime=0 ⇒ 立即到位', r3.done, true);
  near('  值 = target', r3.value, 1, 1e-9);
}

// ══════════ 汇总 ══════════
console.log('\n' + '='.repeat(64));
console.log('SUMMARY pass=' + pass + ' fail=' + fail);
console.log('='.repeat(64));
process.exit(fail ? 1 : 0);
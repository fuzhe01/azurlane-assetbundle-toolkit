#!/usr/bin/env node
/**
 * l2d_sim_selftest2.js — 扩 SIREN `test_dragmachine.mjs` 覆盖度（P2）
 *
 * ## 为什么需要
 * 现有 `l2d_sim_selftest.js` 只验证「模块加载 + 返回非空」（39 断言），不验行为。
 * SIREN 的 `test_dragmachine.mjs` 有 58 KB，覆盖状态机/冷却/连点/type 分支。
 *
 * ## ⚠️ 第一版 10/29 失败，全部是**我猜错了 API 签名**（不是代码有 bug）
 * ```
 * ✗ _relFix(v, [lo,hi], abs, dd)    → 实为 _relFix(v, r)  第二参是**行对象**
 * ✗ _type3RowsOf 返回数组            → 实为返回 {row, at, list} 对象
 * ✗ action_list 在 at 里             → 实为**行上**字段 r.action_list
 * ✗ _coolBlocked 用注入的 now        → 实为 performance.now()（不可注入）
 * ✗ _coolMark 后只阻塞 sec 秒        → 还会设 _trigLock（动作互斥），需 _coolRelease 才解
 * ✗ _gateSets 是对象                 → 实为**函数** _gateSets(g) → {enable, ignore}
 * ```
 * ⇒ 这印证了目标纪律「逐字读真源」：**先读实现再写断言**，不能凭名字猜。
 *
 * ## 用法
 * node scripts/diag/probes/l2d_sim_selftest2.js
 */
'use strict';

const path = require('path');
const { createSandbox, loadModules, MODULES } = require(path.join(__dirname, 'l2d_sim.js'));

let pass = 0, fail = 0;
const failures = [];

function ok(n) { pass++; console.log('  ok   ' + n); }
function bad(n, d) { fail++; failures.push(n + (d ? ' :: ' + d : '')); console.log('  FAIL ' + n + (d ? '  ' + d : '')); }
function eq(n, g, w) {
  const a = JSON.stringify(g), b = JSON.stringify(w);
  if (a === b) ok(n); else bad(n, 'got=' + a + ' want=' + b);
}
function near(n, g, w, eps) {
  eps = eps === undefined ? 1e-9 : eps;
  if (typeof g === 'number' && Math.abs(g - w) <= eps) ok(n);
  else bad(n, 'got=' + g + ' want=' + w);
}
function truthy(n, v) { if (v) ok(n); else bad(n, 'got=' + JSON.stringify(v)); }
function falsy(n, v) { if (!v) ok(n); else bad(n, 'got=' + JSON.stringify(v)); }

const sandbox = createSandbox({});
const load = loadModules(sandbox, MODULES);
console.log('模块加载: loaded=' + load.loaded.length + ' failed=' + Object.keys(load.failed).length);

function ns(name) {
  return sandbox[name] || (sandbox.window && sandbox.window[name]) || null;
}

// ══════════ ① TypeJudge ══════════
console.log('\n=== ① L2DTypeJudge（行可用性 + type3 行查找 + type1 判定）===');
{
  const T = ns('L2DTypeJudge');
  if (!T || typeof T.createTypeJudge !== 'function') {
    bad('L2DTypeJudge.createTypeJudge 不可用');
  } else {
    // ⚠️ action_list 是**行上**字段（不是 at 里），读 l2d_typejudge.js:51 确认
    const ROWS = [
      { draw: 'TouchDrag9', at: { type: 3, down: 1, target: 1 }, action_list: ['a1', 'a2'] },
      { draw: 'TouchDrag1', at: { type: 1 }, action: 'touch_drag1' },
      { draw: 'TouchDrag2', at: { type: 2 }, action: 'touch_drag2' },
      { draw: 'TouchDrag3', at: {} },
      { draw: 'TouchDrag4', at: { type: 3, down: 1, target: 1 } },   // type3 但无 action_list
    ];
    let t3Hold = null;
    const tj = T.createTypeJudge({
      getRows: () => ROWS,
      getRowsOrNull: () => ROWS,
      setT3Hold: (v) => { t3Hold = v; },
    });

    truthy('_rowUsable(有 action) === true', tj._rowUsable(ROWS[1]));
    truthy('_rowUsable(at.down+at.target) === true', tj._rowUsable(ROWS[0]));
    falsy('_rowUsable(空 at) === false', tj._rowUsable(ROWS[3]));
    falsy('_rowUsable(null) === false', tj._rowUsable(null));

    // ⚠️ 返回 {row, at, list} 对象（读 l2d_typejudge.js:52）
    const r3 = tj._type3RowsOf('TouchDrag9');
    truthy('_type3RowsOf(TouchDrag9) 返回对象', r3 && typeof r3 === 'object' && !Array.isArray(r3));
    truthy('  其 .list 是 action_list', r3 && Array.isArray(r3.list) && r3.list.length === 2);
    truthy('  其 .row 是原行', r3 && r3.row === ROWS[0]);
    truthy('_type3RowsOf 大小写不敏感', !!tj._type3RowsOf('touchdrag9'));
    falsy('_type3RowsOf(不存在) === null', !!tj._type3RowsOf('TouchDragX'));
    falsy('_type3RowsOf(type1 行) === null', !!tj._type3RowsOf('TouchDrag1'));
    falsy('_type3RowsOf(type3 但无 action_list) === null', !!tj._type3RowsOf('TouchDrag4'));

    // _type1Judge(am2, heldMs, getParam) → {ok, why, ...}
    const j1 = tj._type1Judge({ param: 'P1', num: 10, time: 0.5 }, 600, () => 10);
    truthy('_type1Judge(参数命中+按住够) .ok === true', j1 && j1.ok === true);
    const j2 = tj._type1Judge({ param: 'P1', num: 10, time: 0.5 }, 100, () => 10);
    // ⚠️ 这里原来写 falsy(..., j2.ok === false) —— 断言本身错了：
    //    falsy 的语义是「第二参必须为假」，而 (j2.ok === false) 求值成 true ⇒ 恒 FAIL。
    //    改用 eq 直接比布尔值。
    eq('_type1Judge(按住不足) .ok === false', j2 && j2.ok, false);
    eq('  其 why 说明原因', j2 && j2.why, '按住时长不足');
    const j3 = tj._type1Judge({ param: 'P1', num: 10, time: 0 }, 0, () => 99);
    eq('_type1Judge(参数偏离) .ok === false', j3 && j3.ok, false);
    eq('  其 why 说明偏离', j3 && j3.why, '参数偏离超过容差');
  }
}

// ══════════ ② Relation ══════════
console.log('\n=== ② L2DRelation._relFix（v, 行对象）—— drag_direct + range_abs + 钳制 ===');
{
  const R = ns('L2DRelation');
  if (!R || typeof R.createRelation !== 'function') {
    bad('L2DRelation.createRelation 不可用');
  } else {
    const rel = R.createRelation({ getCore: () => null, now: () => 0 });

    // ⚠️ 签名是 _relFix(v, r)，r 是**行对象**（读 l2d_relation.js:51-58）
    if (typeof rel._relFix === 'function') {
      const f = rel._relFix;
      // 1) range 钳制：range=[0,1]，v=2 ⇒ 1
      near('_relFix(v=2, range[0,1]) === 1', f(2, { range: [0, 1] }), 1);
      // 2) range 钳制：v=-1 ⇒ 0
      near('_relFix(v=-1, range[0,1]) === 0', f(-1, { range: [0, 1] }), 0);
      // 3) 范围内原样
      near('_relFix(v=0.5, range[0,1]) === 0.5', f(0.5, { range: [0, 1] }), 0.5);
      // 4) range_abs=1 ⇒ 取绝对值
      near('_relFix(v=-0.7, range_abs=1) === 0.7', f(-0.7, { range: [-1, 1], range_abs: 1 }), 0.7);
      // 5) drag_direct=1（仅正向）：v<0 ⇒ 0
      near('_relFix(v=-0.5, drag_direct=1) === 0（仅正向）', f(-0.5, { range: [-1, 1], drag_direct: 1 }), 0);
      // 6) drag_direct=2（仅负向）：v>0 ⇒ 0
      near('_relFix(v=0.5, drag_direct=2) === 0（仅负向）', f(0.5, { range: [-1, 1], drag_direct: 2 }), 0);
      // 7) 缺省 range ⇒ [0,0] ⇒ 恒 0
      near('_relFix(缺省 range) === 0', f(5, {}), 0);
      // 8) 非有限数 ⇒ 0
      near('_relFix(NaN) === 0', f(NaN, { range: [0, 1] }), 0);
    } else {
      bad('L2DRelation._relFix 不可用');
    }

    // statesRef 是函数还是对象？
    truthy('statesRef 存在', rel.statesRef !== undefined && rel.statesRef !== null);
    if (typeof rel.reset === 'function') { rel.reset(); ok('reset() 可调用'); }
    else bad('reset 不可用');
  }
}

// ══════════ ③ Trigger: cooldown ══════════
console.log('\n=== ③ L2DTrigger.createCooldown（冷却 + 动作互斥）===');
{
  const TR = ns('L2DTrigger');
  if (!TR || typeof TR.createCooldown !== 'function') {
    bad('L2DTrigger.createCooldown 不可用');
  } else {
    const cd = TR.createCooldown({ now: () => 0 });

    // 未标记 ⇒ 不阻塞（阴性对照）
    falsy('_coolBlocked(未标记) === false', cd._coolBlocked('g1'));

    // 标记后 ⇒ 阻塞（因为同时设了 _coolUntil 和 _trigLock，读 l2d_trigger.js:57-62）
    cd._coolMark('g1', 4);
    truthy('_coolMark(g1,4) 后 _coolBlocked === true', cd._coolBlocked('g1'));

    // 不同 key 互不影响
    falsy('g2 未标记 ⇒ 不阻塞（独立性）', cd._coolBlocked('g2'));

    // _coolRelease 解除动作互斥（真源 setTriggerActionFlag(false)）
    if (typeof cd._coolRelease === 'function') {
      cd._coolRelease('g1');
      ok('_coolRelease 可调用');
    } else {
      bad('_coolRelease 不可用');
    }

    // 未标记的 key 永远不阻塞（阴性对照）
    falsy('未标记的 g3 不阻塞（阴性对照）', cd._coolBlocked('g3'));

    // 冷却缺省值：_coolMark 不传 sec ⇒ 4 秒（真源 limit_time 缺省）
    cd._coolMark('g9');
    truthy('_coolMark 缺省 sec 也生效', cd._coolBlocked('g9'));
  }
}

// ══════════ ④ Trigger: gate ══════════
console.log('\n=== ④ L2DTrigger.createGate（门控集合）===');
{
  const TR = ns('L2DTrigger');
  if (!TR || typeof TR.createGate !== 'function') {
    bad('L2DTrigger.createGate 不可用');
  } else {
    const g = TR.createGate({});
    // ⚠️ _gateSets 是**函数**（读 l2d_trigger.js:131）
    truthy('_gateSets 是函数', typeof g._gateSets === 'function');
    if (typeof g._gateSets === 'function') {
      const s = g._gateSets('idle1');
      truthy('_gateSets(idle1) 返回对象', s && typeof s === 'object');
      truthy('  含 ignore 字段', s && s.ignore !== undefined);
      truthy('  含 enable 字段', s && s.enable !== undefined);
    }
    // _gateFor(g) → _gateSets(g).ignore
    if (typeof g._gateFor === 'function') {
      const ig = g._gateFor('idle1');
      truthy('_gateFor(idle1) 返回 ignore 集合', ig !== undefined);
    } else {
      bad('_gateFor 不可用');
    }
    // 未设置的门控 ⇒ 不阻塞（阴性对照）
    falsy('_gateBlocked(未设置) === false', g._gateBlocked('x1'));
  }
}

// ══════════ ⑤ 阴性对照：模块缺失 ⇒ 判据必须红 ══════════
console.log('\n=== ⑤ 阴性对照（模块缺失时必须取不到）===');
{
  const sb2 = createSandbox({});
  const r = loadModules(sb2, ['l2d_typejudge.js', 'l2d_nonexistent_p2.js']);
  truthy('存在模块进 loaded', r.loaded.indexOf('l2d_typejudge.js') >= 0);
  truthy('不存在模块进 failed', Object.keys(r.failed).indexOf('l2d_nonexistent_p2.js') >= 0);

  const sb3 = createSandbox({});
  loadModules(sb3, MODULES.filter((x) => x !== 'l2d_typejudge.js'));
  const t3 = sb3.L2DTypeJudge || (sb3.window && sb3.window.L2DTypeJudge);
  falsy('不加载 typejudge ⇒ L2DTypeJudge 取不到（判据有区分力）', !!t3);
}

// ══════════ 汇总 ══════════
console.log('\n' + '='.repeat(64));
console.log('SUMMARY pass=' + pass + ' fail=' + fail);
if (failures.length) {
  console.log('FAILURES:');
  for (const f of failures) console.log('  - ' + f);
}
console.log('='.repeat(64));
process.exit(fail === 0 ? 0 : 1);

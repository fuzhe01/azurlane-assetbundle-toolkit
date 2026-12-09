/**
 * l2d_test_helpers_selftest.js — 三个 helper 的自测（Node 直跑，无依赖）
 *
 * 判据（DoD 6.5：必须有已知阳性 + 已知阴性）：
 *   ① clock:   advance 后 nowSeconds 精确增加；非法 dt 抛错
 *   ② fakes:   假 coreModel 参数读写正确；假 model 记录 motion 调用
 *   ③ trace:   diffTraces 对相同 trace 返回空；对差异 trace 返回差异
 *
 * 用法：node scripts/diag/probes/l2d_test_helpers_selftest.js
 * 退出码：0 = 全过
 */
'use strict';

const path = require('path');
const dir = __dirname;

const { createTestClock } = require(path.join(dir, 'l2d_test_clock.js'));
const { stubLocalStorage, makeCoreModel, makeModel } = require(path.join(dir, 'l2d_test_fakes.js'));
const { createTrace, diffTraces, formatDiffs } = require(path.join(dir, 'l2d_test_trace.js'));

let pass = 0, fail = 0;
function ok(name) { pass++; console.log('  ok   ' + name); }
function bad(name, detail) { fail++; console.log('  FAIL ' + name + (detail ? '  ' + detail : '')); }
function eq(name, got, want) {
  const g = JSON.stringify(got), w = JSON.stringify(want);
  if (g === w) ok(name); else bad(name, 'got=' + g + ' want=' + w);
}
function near(name, got, want, eps) {
  eps = eps || 1e-9;
  if (typeof got === 'number' && Math.abs(got - want) <= eps) ok(name);
  else bad(name, 'got=' + got + ' want=' + want);
}

// ══════════ ① clock ══════════
console.log('\n=== ① l2d_test_clock ===');
{
  const c = createTestClock(0);
  near('初始 0', c.nowSeconds(), 0);
  c.advance(1 / 60);
  near('advance(1/60)', c.nowSeconds(), 1 / 60);
  c.advance(1 / 60);
  near('再 advance(1/60)', c.nowSeconds(), 2 / 60);
  eq('nowMilliseconds', Math.round(c.nowMilliseconds()), Math.round(2 / 60 * 1000));

  // 阴性：非法 dt 必须抛
  let threw = false;
  try { c.advance(-1); } catch (e) { threw = true; }
  eq('阴性: advance(-1) 抛错', threw, true);

  let threw2 = false;
  try { c.advance(NaN); } catch (e) { threw2 = true; }
  eq('阴性: advance(NaN) 抛错', threw2, true);

  // install / restore
  const before = globalThis.performance;
  c.install();
  eq('install 后 performance.now() 受控',
     Math.round(performance.now()), Math.round(2 / 60 * 1000));
  c.restore();
  eq('restore 后 performance 还原', globalThis.performance === before || before === undefined, true);
}

// ══════════ ② fakes ══════════
console.log('\n=== ② l2d_test_fakes ===');
{
  const store = stubLocalStorage();
  localStorage.setItem('k', 'v');
  eq('localStorage 读写', localStorage.getItem('k'), 'v');

  const core = makeCoreModel({
    touch_drag20: { default: 0, min: 0, max: 1 },
    ParamAngleX: { default: 0, min: -30, max: 30 },
  });
  eq('getParameterCount', core.getParameterCount(), 2);
  eq('getParameterIndex', core.getParameterIndex('touch_drag20'), 0);
  eq('默认值', core.getParameterValueById('touch_drag20'), 0);
  core.setParameterValueById('touch_drag20', 1);
  eq('写入后读出', core.getParameterValueById('touch_drag20'), 1);

  // 阴性：不存在的参数返回 0
  eq('阴性: 未知参数读 0', core.getParameterValueById('nonexistent'), 0);
  eq('阴性: 未知参数 index=-1', core.getParameterIndex('nonexistent'), -1);

  const model = makeModel(core, { idleGroup: 'idle1' });
  eq('假 model 初始 group', model.internalModel.motionManager.state.currentGroup, 'idle1');
  model.motion('touch_drag8', 0, 3);
  eq('记录 motion 调用', model._played.length, 1);
  eq('lastPlayed.group', model.lastPlayed().group, 'touch_drag8');
  eq('playedGroup 命中', model.playedGroup('touch_drag8'), true);
  eq('阴性: playedGroup 未播的组', model.playedGroup('touch_drag99'), false);
}

// ══════════ ③ trace ══════════
console.log('\n=== ③ l2d_test_trace ===');
{
  const t = createTrace({ parameterIds: ['touch_drag20', 'Param164'] });
  t.event('click', { draw: 'TouchDrag20' });
  t.frame({ time: 0, dt: 1 / 60, group: 'idle1', params: { touch_drag20: 0, Param164: 0 } });
  t.frame({ time: 1 / 60, dt: 1 / 60, group: 'idle1', params: { touch_drag20: 1, Param164: 0 } });
  t.frame({ time: 2 / 60, dt: 1 / 60, group: 'touch_drag8', params: { touch_drag20: 1, Param164: 0.06 } });

  eq('帧数', t.frames.length, 3);
  eq('事件数', t.events.length, 1);
  eq('第 3 帧 group', t.frames[2].group, 'touch_drag8');
  near('第 3 帧 Param164', t.frames[2].params.Param164, 0.06);

  // 阳性：自己和自己比 → 无差异
  const d0 = diffTraces(t, t);
  eq('阳性: 同 trace 无差异', d0.length, 0);
  eq('formatDiffs 输出', formatDiffs(d0), '✅ 无差异');

  // 阴性：改一个参数 → 必须报差异
  const t2 = JSON.parse(JSON.stringify(t.toJSON()));
  t2.frames[2].params.Param164 = 0.99;
  const d1 = diffTraces(t2, t);
  eq('阴性: 参数差 → 有差异', d1.length > 0, true);
  eq('差异定位到 params.Param164', d1[0].field, 'params.Param164');
  eq('差异帧号', d1[0].frame, 2);

  // 阴性：改 group → 必须报差异
  const t3 = JSON.parse(JSON.stringify(t.toJSON()));
  t3.frames[1].group = 'touch_drag99';
  const d2 = diffTraces(t3, t);
  eq('阴性: group 差 → 有差异', d2.length > 0, true);
  eq('差异定位到 group', d2[0].field, 'group');

  // epsilon 生效
  const t4 = JSON.parse(JSON.stringify(t.toJSON()));
  t4.frames[2].params.Param164 = 0.06 + 1e-7;   // 小于默认 epsilon 1e-5
  const d3 = diffTraces(t4, t);
  eq('epsilon: 微小差异忽略', d3.length, 0);

  // 严格 epsilon
  const d4 = diffTraces(t4, t, { epsilon: 1e-9 });
  eq('epsilon=1e-9: 微小差异被捕获', d4.length > 0, true);
}

// ══════════ ④ 2026-12-09 审核修复的验证 ══════════
console.log('\n=== ④ 审核修复验证 ===');

// ④-1 clock 的 effective 标记（死代码检测）
{
  const C2 = require(path.join(dir, 'l2d_test_clock.js'));
  const ov = C2.installBrowserOverride(0);
  // 页面没切到 __l2Now 时，effective 必须为 false
  eq('clock: 页面未切__l2Now ⇒ effective=false', ov.effective, false);
  ov.advance(1 / 60);
  near('clock: advance 仍能推进', ov.now(), 1000 / 60, 1e-6);
  ov.restore();
  eq('clock: restore 后标记清除', globalThis.__l2ClockOverrideReady, undefined);
}

// ④-2 fakes 的 on/off/update（页面刚需）
{
  const F2 = require(path.join(dir, 'l2d_test_fakes.js'));
  const core2 = F2.makeCoreModel({ p1: { default: 0, min: 0, max: 1 } });
  const m2 = F2.makeModel(core2, { idleGroup: 'idle' });
  const im = m2.internalModel;

  eq('fakes: internalModel.on 存在', typeof im.on, 'function');
  eq('fakes: internalModel.off 存在', typeof im.off, 'function');
  eq('fakes: internalModel.update 存在', typeof im.update, 'function');

  let called = 0;
  const h1 = () => { called++; };
  const h2 = () => { called += 10; };
  im.on('afterMotionUpdate', h1);
  im.on('beforeModelUpdate', h2);
  eq('fakes: 注册了 2 个事件', m2.listenedEvents().sort(), ['afterMotionUpdate', 'beforeModelUpdate']);
  eq('fakes: emit 触发 1 个监听', im.emit('afterMotionUpdate'), 1);
  eq('fakes: 监听被调用', called, 1);
  im.off('afterMotionUpdate', h1);
  eq('fakes: off 后不再触发', im.emit('afterMotionUpdate'), 0);
  eq('fakes: update 计数', (im.update(0.016), im._updateCount), 1);
  near('fakes: update 收到 dt', im._lastDt, 0.016, 1e-9);

  // 阴性：off 未注册的事件不抛
  let threw = false;
  try { im.off('nonexistent', () => {}); } catch (e) { threw = true; }
  eq('fakes 阴性: off 未注册事件不抛错', threw, false);
}

// ④-3 trace 的 compareStates 默认 auto
{
  const T2 = require(path.join(dir, 'l2d_test_trace.js'));
  const ta = T2.createTrace({ parameterIds: ['p'] });
  ta.frame({ time: 0, group: 'idle', params: { p: 0 }, states: { coolUntil: 0.5 } });
  const tb = JSON.parse(JSON.stringify(ta.toJSON()));
  tb.frames[0].states.coolUntil = 0.9;   // 只改 states，params/group 全同

  // 旧行为（compareStates=[]）会漏掉
  const dExplicit = T2.diffTraces(tb, ta, { compareStates: [] });
  eq('trace: 显式 compareStates=[] ⇒ 漏掉 states 差异', dExplicit.length, 0);

  // 新默认 auto 必须抓到
  const dAuto = T2.diffTraces(tb, ta);
  eq('trace: 默认 auto ⇒ 抓到 states 差异', dAuto.length > 0, true);
  eq('trace: 定位到 states.coolUntil', dAuto[0].field, 'states.coolUntil');
  eq('trace: actual 值', dAuto[0].actual, 0.9);
  eq('trace: expected 值', dAuto[0].expected, 0.5);
}

// ══════════ 汇总 ══════════
console.log('\n' + '='.repeat(60));
console.log('SUMMARY pass=' + pass + ' fail=' + fail);
console.log('='.repeat(60));
process.exit(fail ? 1 : 0);
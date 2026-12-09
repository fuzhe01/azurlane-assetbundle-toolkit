/**
 * l2d_hud_data_selftest.js — HUD 数据聚合层自测（Node，假 coreModel）
 *
 * 判据（DoD 6.5 双向）：
 *   阳性：给定已知输入，各组读数与预期一致
 *   阴性：改一个输入，对应读数必须变
 */
'use strict';

const path = require('path');
// 被测模块在 gallery_src/（页面正本），测试在 scripts/diag/probes/
const GALLERY_SRC = path.resolve(__dirname, '..', '..', '..', 'gallery_src');

// 造一个假 window
global.window = global;
global.performance = { now: () => 1000 };   // 固定 1 秒

const H = require(path.join(GALLERY_SRC, 'l2d_hud_data.js'));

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

// ══════════ 造假 coreModel ══════════
function makeCore(params, drawables) {
  const ids = Object.keys(params);
  const vals = ids.map((k) => params[k]);
  drawables = drawables || [];
  return {
    getParameterCount: () => ids.length,
    getParameterIndex: (id) => ids.indexOf(id),
    getParameterValueByIndex: (i) => vals[i],
    getParameterValueById: (id) => { const i = ids.indexOf(id); return i < 0 ? 0 : vals[i]; },
    setParameterValueById: (id, v) => { const i = ids.indexOf(id); if (i >= 0) vals[i] = v; },
    getDrawableCount: () => drawables.length,
    getDrawableId: (i) => drawables[i].name,
    getDrawableDynamicFlagIsVisible: (i) => drawables[i].vis,
    getDrawableOpacity: (i) => drawables[i].op,
  };
}

function makeModel(core, group) {
  return {
    scale: { x: 0.5, y: 0.5 },
    __skinKey: 'testmodel',
    internalModel: {
      coreModel: core,
      settings: { motions: { idle: [{ File: 'motion/idle.motion3.json' }],
                             touch_drag8: [{ File: 'motion/touch_drag8.motion3.json' }] } },
      motionManager: {
        state: { currentGroup: group || 'idle' },
        groups: { idle: 'idle' },
        playing: false,
      },
    },
  };
}

// ══════════ ① 机器组 ══════════
console.log('\n=== ① machine（SIREN hudInfo 对应）===');
{
  const core = makeCore({ touch_drag20: 0.5, Param164: 0.25, MoveCamera: -1 },
                        [{ name: 'ArtMesh1', vis: true, op: 1 },
                         { name: 'ArtMesh2', vis: false, op: 0 }]);
  const model = makeModel(core, 'idle15');
  window.__l2ModelRef = () => model;
  window.__L2_MAP = {
    testmodel: [
      { draw: 'TouchDrag20', kind: 'circle', param: 'touch_drag20',
        at: { type: 2, circle: true } },
      { draw: 'TouchDrag8', kind: 'action', param: 'Param164',
        at: { type: 11, num: [0, 0.5], action: 'touch_drag8' } },
    ],
  };

  const snap = H.collect({});

  eq('skinKey', snap.skinKey, 'testmodel');
  eq('group', snap.group, 'idle15');
  eq('★ idle 变体号（idle15 → 15）', snap.machine.idle, 15);
  /* machines 是从 __L2_MAP 的行里取 param 再读 core：
     __L2_MAP.testmodel 有 2 行（touch_drag20 / Param164）
     ⇒ machines 应为 2，不是 3
     （MoveCamera 在 core 里但不在行里，按 SIREN 语义"各机器参数"= 有机器行的参数）
     ⚠️ 这正是"读载荷不读想象"的例子：我一开始以为 core 里的都算 */
  eq('machines 数量（= __L2_MAP 行的 param 去重）', snap.machine.machines.length, 2);
  eq('machines 参数名', snap.machine.machines.map((x) => x[0]),
     ['touch_drag20', 'Param164']);
  near('machines[0] 值', snap.machine.machines[0][1], 0.5, 1e-4);
  eq('gates 数量（type=11 一行）', snap.machine.gates.length, 1);
  eq('gate.zone', snap.machine.gates[0].zone, 'TouchDrag8');
  eq('gate.bands 数量', snap.machine.gates[0].bands.length, 1);
  near('gate.value', snap.machine.gates[0].value, 0.25, 1e-4);

  // 阴性：改 group，idle 必须变
  const snap2 = H.collect({ group: 'idle' });
  eq('阴性: group=idle ⇒ idle 变体号 1', snap2.machine.idle, 1);
  const snap3 = H.collect({ group: 'touch_drag1' });
  eq('阴性: 非 idle 组 ⇒ idle=null', snap3.machine.idle, null);
}

// ══════════ ② 动作组 ══════════
console.log('\n=== ② motion ===');
{
  const snap = H.collect({});
  eq('motion.name', snap.motion.name, 'idle15');
  eq('motion.clips 数量', snap.motion.clips.length, 2);
  eq('motion.clips 内容', snap.motion.clips, ['idle', 'touch_drag8']);

  // 阴性：换 group
  const s2 = H.collect({ group: 'touch_drag8' });
  eq('阴性: motion.name 跟随 group', s2.motion.name, 'touch_drag8');
}

// ══════════ ③ 状态组 ══════════
console.log('\n=== ③ state（drawable 可见性）===');
{
  const snap = H.collect({});
  eq('state.total', snap.state.total, 2);
  eq('state.litCount（只有 ArtMesh1 亮）', snap.state.litCount, 1);
  eq('state.lit 内容', snap.state.lit, ['ArtMesh1']);

  // 阴性：改可见性
  const core2 = makeCore({ p: 0 }, [{ name: 'A', vis: true, op: 1 },
                                    { name: 'B', vis: true, op: 0.5 }]);
  window.__l2ModelRef = () => makeModel(core2, 'idle');
  const s2 = H.collect({});
  eq('阴性: 两个都亮 ⇒ litCount=2', s2.state.litCount, 2);
  // 恢复
  const core3 = makeCore({ touch_drag20: 0.5, Param164: 0.25, MoveCamera: -1 },
                         [{ name: 'ArtMesh1', vis: true, op: 1 },
                          { name: 'ArtMesh2', vis: false, op: 0 }]);
  window.__l2ModelRef = () => makeModel(core3, 'idle15');
}

// ══════════ ④ 差分组 ══════════
console.log('\n=== ④ diff（曲线应值 vs 实值）===');
{
  window.MOTION_CURVES = { testmodel: { idle15: ['touch_drag20', 'Param164'] } };
  window.__l2CurveNatureOf = (g, p, sk) => (p === 'touch_drag20' ? 'const' : 'anim');
  const snap = H.collect({});
  eq('diff.count', snap.diff.count, 2);
  eq('diff.rows[0].id', snap.diff.rows[0].id, 'touch_drag20');
  eq('diff.rows[0].nature', snap.diff.rows[0].nature, 'const');
  eq('diff.rows[1].nature', snap.diff.rows[1].nature, 'anim');
  near('diff.rows[0].actual', snap.diff.rows[0].actual, 0.5, 1e-4);

  // 阴性：换 group（MOTION_CURVES 里没有）⇒ count=0
  const s2 = H.collect({ group: 'no_such_group' });
  eq('阴性: 无曲线组 ⇒ count=0', s2.diff.count, 0);
}

// ══════════ ⑤ 交互点组 ══════════
console.log('\n=== ⑤ tap（判定区）===');
{
  window.__L2_SCREENOF = (name) => (name === 'TouchDrag20'
    ? { cx: 700, cy: 500, n: 180 } : null);
  const snap = H.collect({});
  eq('tap.count', snap.tap.count, 2);
  const a0 = snap.tap.areas.find((x) => x.draw === 'TouchDrag20');
  eq('TouchDrag20.onScreen（有 SCREENOF）', a0.onScreen, true);
  near('TouchDrag20.cx', a0.cx, 700, 1e-9);
  eq('TouchDrag20.circle', a0.circle, true);
  const a1 = snap.tap.areas.find((x) => x.draw === 'TouchDrag8');
  eq('阴性: TouchDrag8.onScreen（无 SCREENOF）', a1.onScreen, false);
}

// ══════════ ⑥ 取景组 ══════════
console.log('\n=== ⑥ view ===');
{
  window.__l2UserZoom = 1.25;
  window.__l2DragScale = 1.2;
  const snap = H.collect({});
  near('view.zoom', snap.view.zoom, 1.25, 1e-6);
  near('view.dragScale', snap.view.dragScale, 1.2, 1e-6);
  near('view.scale（从 model.scale.x）', snap.view.scale, 0.5, 1e-4);
  eq('阴性: 未设 offX ⇒ 0', snap.view.offX, 0);
}

// ══════════ ⑦ 安装与全局 ══════════
console.log('\n=== ⑦ install ===');
{
  const fn = H.install();
  eq('install 返回函数', typeof fn, 'function');
  const snap = fn({});
  eq('__l2Hud 已挂', typeof window.__l2Hud, 'object');
  eq('__l2Hud.skinKey', window.__l2Hud.skinKey, 'testmodel');
  // 再调一次，应返回新快照（不是同一个引用）
  const snap2 = fn({});
  eq('两次调用返回不同引用', snap === snap2, false);
}

// ══════════ ⑧ 时源统一 ══════════
console.log('\n=== ⑧ 时源（S11 配合）===');
{
  const snap = H.collect({});
  eq('t 来自 performance.now（1 秒）', snap.t, 1);
  // 用 __l2Now 覆盖
  window.__l2Now = () => 5000;
  const s2 = H.collect({});
  eq('阴性: __l2Now 生效 ⇒ t=5', s2.t, 5);
  delete window.__l2Now;
}

console.log('\n' + '='.repeat(64));
console.log('SUMMARY pass=' + pass + ' fail=' + fail);
console.log('='.repeat(64));
process.exit(fail ? 1 : 0);
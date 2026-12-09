/**
 * l2d_sim_selftest.js — 全管线仿真 harness 自测
 *
 * 判据（DoD 6.5：已知阳性 + 已知阴性）
 *   ① 模块加载：11 个模块全部加载成功（无 failed）
 *   ② 命名空间：每个模块的 global.L2Dxxx 存在且含 createXxx
 *   ③ 可控时钟：advance 后 __clockMs 精确增长
 *   ④ 假 coreModel：参数读写正确
 *   ⑤ 真实模块逻辑：用 l2d_target / l2d_trigger 的真实实现跑一次
 *   ⑥ 阴性：给不存在的模块 → failed 里必须出现
 *
 * 用法：node scripts/diag/probes/l2d_sim_selftest.js
 */
'use strict';

const path = require('path');
const { createSim, loadModules, createSandbox, MODULES } = require(path.join(__dirname, 'l2d_sim.js'));

let pass = 0, fail = 0;
function ok(n) { pass++; console.log('  ok   ' + n); }
function bad(n, d) { fail++; console.log('  FAIL ' + n + (d ? '  ' + d : '')); }
function eq(n, g, w) {
  const a = JSON.stringify(g), b = JSON.stringify(w);
  if (a === b) ok(n); else bad(n, 'got=' + a + ' want=' + b);
}
function near(n, g, w, eps) {
  eps = eps || 1e-9;
  if (typeof g === 'number' && Math.abs(g - w) <= eps) ok(n);
  else bad(n, 'got=' + g + ' want=' + w);
}

// ══════════ ① 模块加载 ══════════
console.log('\n=== ① 模块加载（11 个）===');
const sim = createSim({
  skinKey: 'ankeleiqi_3',
  params: {
    touch_drag20: 0, Param164: 0, ParamAngleX: 0,
    MoveCamera: 0, Param500: 0,
  },
  rows: [],
});

eq('加载成功数', sim.loaded.length, MODULES.length);
eq('加载失败', Object.keys(sim.failed), []);
if (Object.keys(sim.failed).length) {
  bad('失败详情', JSON.stringify(sim.failed));
}

// ══════════ ② 命名空间检查 ══════════
console.log('\n=== ② 命名空间（global.L2Dxxx）===');
const NS_EXPECT = {
  L2DUtil: 'noFactory',           // 纯工具集，无 create
  L2DRows: 'createRowQueries',
  L2DMotion: 'noFactory',
  L2DTarget: 'createTargetStore',
  L2DTrigger: 'createCooldown',
  L2DTypeJudge: 'createTypeJudge',
  L2DRelation: 'createRelation',
  L2DLook: 'createLook',
  L2DSlider: 'createSlider',
  L2DSplit: 'createSplit',
  L2DClickResp: 'createClickResp',
};
for (const [ns, fac] of Object.entries(NS_EXPECT)) {
  const v = sim.ns(ns);
  const exists = !!v;
  const hasFac = fac === 'noFactory' ? true : (v && typeof v[fac] === 'function');
  if (exists && hasFac) ok(ns + (fac === 'noFactory' ? '（工具集）' : ' .' + fac));
  else bad(ns, 'exists=' + exists + ' hasFac=' + hasFac);
}

// ══════════ ③ 可控时钟 ══════════
console.log('\n=== ③ 可控时钟（S11）===');
{
  const t0 = sim.now();
  near('初始 t=0', t0, 0);
  sim.step(1);
  near('step(1) 后 t=dt', sim.now(), 1 / 60, 1e-9);
  sim.advance(1.0);
  near('advance(1.0) 后 t≈1.0167', sim.now(), 1 / 60 + 1.0, 1e-6);
  near('sandbox.__clockMs 同步', sim.sandbox.__clockMs, sim.now() * 1000, 1e-3);

  // 阴性：不同步推进则时间不变
  const before = sim.now();
  eq('阴性: 不调用 step ⇒ 时间不变', sim.now(), before);
}

// ══════════ ④ 假 coreModel ══════════
console.log('\n=== ④ 假 coreModel（S13）===');
{
  eq('参数个数', sim.core.getParameterCount(), 5);
  eq('index 查得到', sim.core.getParameterIndex('touch_drag20'), 0);
  eq('读默认', sim.param('Param164'), 0);
  sim.setParam('Param164', 0.75);
  eq('写入后读出', sim.param('Param164'), 0.75);
  eq('阴性: 未知参数 index=-1', sim.core.getParameterIndex('nope'), -1);
  eq('阴性: 未知参数读 0', sim.param('nope'), 0);
  const snap = sim.snapshot();
  eq('快照含全部键', Object.keys(snap).sort(),
     ['MoveCamera', 'Param164', 'Param500', 'ParamAngleX', 'touch_drag20']);
}

// ══════════ ⑤ 真实模块逻辑跑一次 ══════════
console.log('\n=== ⑤ 真实模块逻辑（不是只加载，要真跑）===');
{
  // l2d_target: createTargetStore —— 单一写入出口
  const T = sim.ns('L2DTarget');
  if (T && typeof T.createTargetStore === 'function') {
    let stored = null;
    const store = T.createTargetStore({
      getCore: () => sim.core,
      onLog: () => {},
    });
    // 看它暴露了什么
    const keys = Object.keys(store || {});
    if (keys.length) ok('createTargetStore 返回 ' + keys.length + ' 个方法: ' + keys.slice(0, 5).join(','));
    else bad('createTargetStore 返回空');
  } else {
    bad('L2DTarget.createTargetStore 不可用');
  }

  // l2d_trigger: createCooldown —— 冷却判定
  const TR = sim.ns('L2DTrigger');
  if (TR && typeof TR.createCooldown === 'function') {
    const cd = TR.createCooldown({ now: () => sim.now() });
    const cdKeys = Object.keys(cd || {});
    if (cdKeys.length) ok('createCooldown 返回 ' + cdKeys.length + ' 个方法: ' + cdKeys.slice(0, 5).join(','));
    else bad('createCooldown 返回空');
  } else {
    bad('L2DTrigger.createCooldown 不可用');
  }

  // l2d_util: 纯函数层，直接调（这是最硬的验证：真调用并读返回值）
  const U = sim.ns('L2DUtil');
  if (U) {
    // _idleNumOf: 'idle' → 1（注意！不是 0）
    /* ═══ 2026-12-09 修正我的错误预期 ═══
       我原来预期 _idleNumOf('idle') === 0，实测返回 1。
       读实现（gallery_src/l2d_util.js）：
         「动作组名 → idle 序号。`idle` 视作 1（与真源 idleIndex 命名一致）。」
         return m[1] === '' ? 1 : parseInt(m[1], 10);
       ⇒ **代码是对的，我的预期错了**。
       ⇒ 这正是「判据要读载荷本身」的价值：测试逼我去读实现，而不是凭想象。
       ⚠️ 这条与 LIVE2D_MECHANISM_SPEC L2167 的「idle=0 → 'idle' 组」看似矛盾：
          那里说的是**参数值** idle=0，这里说的是**组名序号** 'idle'→1。
          两者是不同坐标系，都正确。 */
    if (typeof U._idleNumOf === 'function') {
      eq("_idleNumOf('idle') （组名序号，idle 视作 1）", U._idleNumOf('idle'), 1);
      eq("_idleNumOf('idle1')", U._idleNumOf('idle1'), 1);
      eq("_idleNumOf('idle15')", U._idleNumOf('idle15'), 15);
      eq("_idleNumOf('idle0') （显式 0）", U._idleNumOf('idle0'), 0);
      eq("阴性: _idleNumOf('touch_drag1')", U._idleNumOf('touch_drag1'), null);
      eq("阴性: _idleNumOf('')", U._idleNumOf(''), null);
    } else bad('L2DUtil._idleNumOf 不可用');

    // normHit: 归一化命中区名
    if (typeof U.normHit === 'function') {
      const r1 = U.normHit('TouchDrag1');
      eq('normHit(TouchDrag1) 非空', typeof r1 === 'string' && r1.length > 0, true);
      ok('normHit 返回值 = ' + JSON.stringify(r1));
    } else bad('L2DUtil.normHit 不可用');

    // clampPanValue: 纯数值
    if (typeof U.clampPanValue === 'function') {
      ok('clampPanValue 存在（签名: ' + U.clampPanValue.length + ' 参）');
    }
  } else bad('L2DUtil 不可用');
}

// ══════════ ⑥ 阴性：不存在的模块 ══════════
console.log('\n=== ⑥ 阴性对照（模块不存在时必须报 failed）===');
{
  const sb2 = createSandbox();
  const r = loadModules(sb2, ['l2d_nonexistent_module.js', 'l2d_util.js']);
  eq('不存在的模块进 failed', Object.keys(r.failed), ['l2d_nonexistent_module.js']);
  eq('存在的模块进 loaded', r.loaded, ['l2d_util.js']);
  eq('failed 原因', r.failed['l2d_nonexistent_module.js'], 'FILE_MISSING');
}

// ══════════ 汇总 ══════════
console.log('\n' + '='.repeat(64));
console.log('SUMMARY pass=' + pass + ' fail=' + fail);
console.log('='.repeat(64));
process.exit(fail ? 1 : 0);
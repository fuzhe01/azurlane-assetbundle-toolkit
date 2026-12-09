/**
 * l2d_hud_data_selftest.js — HUD 数据聚合层自测（Node，假 coreModel）
 *
 * ═══ 2026-12-09 审核重写 ═══
 * ## 上一版的问题（审核实测）
 * ```
 * ① 直接崩溃：仍喂 window.__L2_MAP（已废弃），实现改读 __l2RowsOf
 *    ⇒ machines=0 ⇒ machines[0][1] TypeError
 *    ⇒ "41 项全过"是假的
 * ② 喂的形态系统性偏离真实页面：
 *    自测喂                       真实页面
 *    __l2UserZoom = 1.25（数值）   function(){...}
 *    window.__L2_MAP = {...}       不存在，真名 KEY2ROWS_CACHE
 *    __l2GetGate                   0 次出现
 *    _gateEnable 是 Set            0 次出现
 *    ⇒ whitelist 恒 0 这类错测不到
 * ```
 * ## 本版的判据纪律
 * ```
 * · 喂**真实形态**：函数型 __l2UserZoom、Set 型 _gateEnable、__l2RowsOf
 * · 每个关键组必须有**双向**（Array 与 Set 都能过；改值读数跟着变）
 * · 断言数不追求多，追求每条都有区分力
 * ```
 */
'use strict';

const path = require('path');
const GALLERY_SRC = path.resolve(__dirname, '..', '..', '..', 'gallery_src');

global.window = global;
global.performance = { now: () => 1000 };

const H = require(path.join(GALLERY_SRC, 'l2d_hud_data.js'));
/* 2026-12-10 批17：加载 l2d_motion.js 以启用精确的贝塞尔求解路径
   （l2d_hud_data 的 _segValueAt 优先委托 L2DMotion._l2SampleCurve）*/
try {
  require(path.join(GALLERY_SRC, 'l2d_motion.js'));
} catch (e) {
  console.log('[warn] l2d_motion.js 未加载，将走近似实现');
}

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

const ROWS = [
  { draw: 'TouchDrag20', kind: 'circle', param: 'touch_drag20',
    at: { type: 2, circle: true } },
  { draw: 'TouchDrag8', kind: 'action', param: 'Param164',
    at: { type: 11, num: [0, 0.5], action: 'touch_drag8' } },
];

function makeModel(core, group, skinKey) {
  return {
    scale: { x: 0.5, y: 0.5 },
    __skinKey: skinKey || 'testmodel',
    internalModel: {
      coreModel: core,
      settings: {
        name: skinKey || 'testmodel',       // 真实形态：settings.name
        motions: { idle: [{ File: 'motion/idle.motion3.json' }],
                   touch_drag8: [{ File: 'motion/touch_drag8.motion3.json' }] },
      },
      motionManager: {
        state: { currentGroup: group || 'idle' },
        groups: { idle: 'idle' },
        playing: false,
      },
    },
  };
}

/** 夹具：按真实页面形态建全套全局 */
function fixture(opts) {
  opts = opts || {};
  const core = makeCore(
    opts.params || { touch_drag20: 0.5, Param164: 0.25 },
    opts.drawables || [{ name: 'ArtMesh1', vis: true, op: 1 },
                       { name: 'ArtMesh2', vis: false, op: 0 }]);
  const model = makeModel(core, opts.group || 'idle15', opts.skinKey || 'testmodel');
  const rows = opts.rows === undefined ? ROWS : opts.rows;

  window.__l2ModelRef = () => model;
  // ★ 每次 fixture 清几何缓存（否则读到上一个用例的结果）
  delete window.__l2TapGeomCache;
  // ★ 真实形态：函数出口，不是属性
  window.__l2RowsOf = (k) => (k === (opts.skinKey || 'testmodel') ? rows : null);
  // ★ 真实形态：函数，返回数值
  window.__l2UserView = { zoom: opts.zoom === undefined ? 1 : opts.zoom,
                          offX: opts.offX || 0, offY: opts.offY || 0 };
  window.__l2UserZoom = function () { return window.__l2UserView.zoom; };
  window.__l2UserOffX = function () { return window.__l2UserView.offX; };
  window.__l2UserOffY = function () { return window.__l2UserView.offY; };
  // ★ 真实形态：gate.enable 是 Set（l2d_trigger.js L147 new Set()）
  window.__l2GetGate = () => (opts.gate === undefined
    ? { enable: new Set(['touch_idle1', 'touch_idle2', 'touch_idle3']), ignore: null }
    : opts.gate);
  // ★ 真实形态：冷却调试出口
  window.__l2CoolDbg = opts.coolDbg === undefined
    ? () => ({ until: [], lock: [], def: 4, gameMode: true })
    : opts.coolDbg;
  // ★ 真实形态：强播入口（页面的 __l2play）
  if (opts.play === undefined) {
    window.__l2play = function (n, i) { return true; };
  } else if (opts.play === null) {
    delete window.__l2play;
  } else {
    window.__l2play = opts.play;
  }
  return { core, model, rows };
}

// ══════════ ① machine 组 ══════════
console.log('\n=== ① machine（喂真实形态：__l2RowsOf + Set 型 gate）===');
{
  fixture();
  const snap = H.collect({});
  eq('skinKey（从 model.__skinKey）', snap.skinKey, 'testmodel');
  eq('group', snap.group, 'idle15');
  eq('★ idle 变体号（idle15 → 15）', snap.machine.idle, 15);
  eq('machines 数量（= rows 的 param 去重）', snap.machine.machines.length, 2);
  eq('machines 参数名', snap.machine.machines.map((x) => x[0]),
     ['touch_drag20', 'Param164']);
  near('machines[0] 值', snap.machine.machines[0][1], 0.5, 1e-4);
  eq('gates 数量（type=11 一行）', snap.machine.gates.length, 1);
  near('gate.value', snap.machine.gates[0].value, 0.25, 1e-4);

  // ★★ S1 的核心：Set 型 gate 必须被识别
  eq('★★ whitelist（Set 型 enable）', snap.machine.whitelist, 3);
  eq('★★ wlIdle（Set 型，应为 1+2+3）', snap.machine.wlIdle, '1+2+3');

  // 阴性：Array 型也要能过（双向判据）
  fixture({ gate: { enable: ['touch_idle1', 'touch_idle2'], ignore: null } });
  const s2 = H.collect({});
  eq('阴性: whitelist（Array 型 enable）', s2.machine.whitelist, 2);
  eq('阴性: wlIdle（Array 型）', s2.machine.wlIdle, '1+2');

  // 阴性：enable=null ⇒ 0
  fixture({ gate: { enable: null, ignore: null } });
  eq('阴性: enable=null ⇒ whitelist null（与 0 区分）',
     H.collect({}).machine.whitelist, null);

  // ★ able 现在从 __l2CoolDbg 读（不再是恒 null）
  fixture({ coolDbg: () => ({ until: ['m|a'], lock: ['m|b'], def: 4 }) });
  const s3 = H.collect({});
  eq('★ able 从 __l2CoolDbg 读到 2 个键', (s3.machine.able || []).length, 2);
  eq('ableNote 为空（出口存在）', s3.machine.ableNote, '');

  // 阴性：冷却空 ⇒ able null
  fixture({ coolDbg: () => ({ until: [], lock: [], def: 4 }) });
  eq('阴性: 冷却空 ⇒ able null', H.collect({}).machine.able, null);

  // 阴性：无 __l2CoolDbg ⇒ able null + ableNote 有说明
  fixture();
  delete window.__l2CoolDbg;
  const s4 = H.collect({});
  eq('阴性: 无出口 ⇒ able null', s4.machine.able, null);
  eq('阴性: ableNote 说明缺出口', s4.machine.ableNote, '缺 __l2CoolDbg 出口');

  // idle 阴性
  fixture({ group: 'idle' });
  eq('阴性: group=idle ⇒ idle 变体号 1', H.collect({}).machine.idle, 1);
  fixture({ group: 'touch_drag1' });
  eq('阴性: 非 idle 组 ⇒ idle=null', H.collect({}).machine.idle, null);
}

// ══════════ ② motion 组 ══════════
console.log('\n=== ② motion ===');
{
  fixture();
  const snap = H.collect({});
  eq('motion.name', snap.motion.name, 'idle15');
  eq('motion.clips 数量', snap.motion.clips.length, 2);
  eq('motion.clips 内容', snap.motion.clips, ['idle', 'touch_drag8']);
  eq('阴性: motion.name 跟随 group', H.collect({ group: 'touch_drag8' }).motion.name,
     'touch_drag8');
}

// ══════════ ③ state 组 ══════════
console.log('\n=== ③ state（drawable 可见性）===');
{
  fixture();
  const snap = H.collect({});
  eq('state.total', snap.state.total, 2);
  eq('state.litCount（只有 ArtMesh1 亮）', snap.state.litCount, 1);
  eq('state.lit 内容', snap.state.lit, ['ArtMesh1']);

  fixture({ drawables: [{ name: 'A', vis: true, op: 1 },
                        { name: 'B', vis: true, op: 0.5 }] });
  eq('阴性: 两个都亮 ⇒ litCount=2', H.collect({}).state.litCount, 2);

  // ★ 阴性：opacity 极低不算亮（这是审核说"变异 2 零区分力"的补丁）
  fixture({ drawables: [{ name: 'A', vis: true, op: 0.005 }] });
  eq('★ 阴性: op=0.005 不算亮（阈值 0.01）', H.collect({}).state.litCount, 0);
  fixture({ drawables: [{ name: 'A', vis: true, op: 0.02 }] });
  eq('★ 阴性: op=0.02 算亮', H.collect({}).state.litCount, 1);
}

// ══════════ ④ diff 组 ══════════
console.log('\n=== ④ diff（曲线应值 vs 实值）===');
{
  fixture();
  window.MOTION_CURVES = { testmodel: { idle15: ['touch_drag20', 'Param164'] } };
  window.__l2CurveNatureOf = (g, p) => (p === 'touch_drag20' ? 'const' : 'anim');
  const snap = H.collect({});
  /* 2026-12-10 审核 P0：diff 改为真差分语义
     source='motion3-curves' 时 count 是 |d|>eps 的条数，不是参数总数 */
  /* 2026-12-10 审核 P0：本 fixture 只喂了 MOTION_CURVES（ID 列表），
     没喂 __l2Motion3Cache（带值曲线）⇒ source 必为 'id-list-only'
     这才是诚实行为：有清单但无期望值 ⇒ 不假装能算差分 */
  eq('diff.source（无带值曲线 ⇒ id-list-only）', snap.diff.source, 'id-list-only');
  eq('diff.count（无期望值时恒 0，不假装有差异）', snap.diff.count, 0);
  eq('diff.total（曲线参数总数 2）', snap.diff.total, 2);

  // ★ 阳性：喂带值曲线表 + 时间出口后必须算出真差分
  /* 2026-12-10 审核 H2 修复后：光有曲线表不够，还必须有时刻
     否则 readDiff 明确返回 source='no-motion-time'（不再静默用 t=0）*/
  window.__l2Motion3Cache = {
    'testmodel|idle15': {
      touch_drag20: [0.0, 0.4],                 // 常量段 ⇒ want=0.4
      Param164: [0.0, 0.2],                     // want=0.2
      ParamRing: [0.0, -1, 0, 1.0, -1],         // 线性段 ⇒ want=-1
    },
  };
  // ① 无时间出口 ⇒ 明确 no-motion-time（H2 的判据）
  delete window.__l2MotionTime;
  const dNoT = H.collect({}).diff;
  eq('★ H2: 有曲线但无时刻 ⇒ source=no-motion-time',
     dNoT.source, 'no-motion-time');
  eq('★ H2: 此时不算差异（count=0，不静默用 t=0）', dNoT.count, 0);
  eq('★ H2: 但仍报曲线参数总数', dNoT.total, 3);

  // ② 有时刻 ⇒ 真差分
  window.__l2MotionTime = function () { return 0; };
  const d2 = H.collect({}).diff;
  eq('★ 有带值曲线 + 时刻 ⇒ source=motion3-curves', d2.source, 'motion3-curves');
  eq('★ 曲线参数总数 3', d2.total, 3);
  /* core 里 touch_drag20=0.5 vs want=0.4 ⇒ d=0.1 > 0.05 ⇒ 命中
     Param164=0.25 vs want=0.2 ⇒ d=0.05，不 > 0.05 ⇒ 不命中
     ParamRing=-1 vs want=-1 ⇒ d=0 ⇒ 不命中 */
  eq('★ 差异条数（只有 1 条超阈）', d2.count, 1);
  eq('★ 差异行 id', d2.rows[0] && d2.rows[0].id, 'touch_drag20');
  near('★ want', d2.rows[0] && d2.rows[0].want, 0.4, 1e-3);
  near('★ got', d2.rows[0] && d2.rows[0].got, 0.5, 1e-3);
  near('★ d', d2.rows[0] && d2.rows[0].d, 0.1, 1e-3);

  // ③ ★ 阴性（H2 的核心）：换时刻 ⇒ want 必须变
  window.__l2Motion3Cache['testmodel|idle15'] = {
    Param164: [0.0, 0.2, 0, 2.0, 0.8],        // 线性：t=0 得 0.2，t=1 得 0.5
  };
  window.__l2MotionTime = function () { return 0; };
  const dT0 = H.collect({}).diff;
  window.__l2MotionTime = function () { return 1; };
  const dT1 = H.collect({}).diff;
  eq('★ H2 阴性: t=0 与 t=1 的 total 相同', dT0.total, dT1.total);
  // t=0: want=0.2, got=0.25 ⇒ d=0.05 不超阈 ⇒ 不在 rows
  eq('★ H2 阴性: t=0 时 Param164 不超阈', dT0.count, 0);
  // t=1: want=0.5, got=0.25 ⇒ d=-0.25 超阈 ⇒ 在 rows
  eq('★ H2 阴性: t=1 时 Param164 超阈', dT1.count, 1);
  near('★ H2 阴性: t=1 的 want=0.5',
       dT1.rows[0] && dT1.rows[0].want, 0.5, 1e-3);
  near('★ H2 阴性: t=1 的 d=-0.25',
       dT1.rows[0] && dT1.rows[0].d, -0.25, 1e-3);

  delete window.__l2MotionTime;
  delete window.__l2Motion3Cache;
  eq('阴性: 无曲线组 ⇒ source=no-curve-table',
     H.collect({ group: 'no_such' }).diff.source, 'no-curve-table');
}

// ══════════ ⑤ tap 组 ══════════
console.log('\n=== ⑤ tap（判定区，优先 SCREENIN）===');
{
  fixture();
  /* ═══ 2026-12-09 修复：onScreen 现在优先走 __L2_SCREENIN ═══
     页面注释（S971）说明：SCREENOF 对 no-entry 区必然 null（它们永远不会赢），
     199 个区里有 135 个拿不到点 ⇒ 必须用 SCREENIN 才覆盖得全。
     本测试同时喂两个出口，验证优先级与退化路径。
  */
  window.__L2_SCREENIN = (name) => {
    if (name === 'TouchDrag20') {
      return { ok: { cx: 700, cy: 500, vx: 1.2, vy: -0.3 }, box: [0, 0, 10, 10] };
    }
    return { why: 'NO_INSIDE' };        // TouchDrag8 不可达
  };
  window.__L2_SCREENOF = (name) => (name === 'TouchDrag20'
    ? { cx: 999, cy: 999, n: 180 } : null);   // 故意给不同的值，验证优先级

  const snap = H.collect({});
  eq('tap.count', snap.tap.count, 2);
  const a0 = snap.tap.areas.find((x) => x.draw === 'TouchDrag20');
  eq('★ TouchDrag20.onScreen（SCREENIN 成功）', a0.onScreen, true);
  near('★ cx 取自 SCREENIN 不是 SCREENOF', a0.cx, 700, 1e-9);
  near('★ cy 取自 SCREENIN', a0.cy, 500, 1e-9);
  eq('why 为空（成功时）', a0.why, null);

  const a1 = snap.tap.areas.find((x) => x.draw === 'TouchDrag8');
  eq('★ 阴性: TouchDrag8.onScreen（SCREENIN 说 NO_INSIDE）', a1.onScreen, false);
  eq('★ 阴性: why 被带出来便于诊断', a1.why, 'NO_INSIDE');

  // 退化路径：没有 SCREENIN 时退回 SCREENOF
  delete window.__L2_SCREENIN;
  delete window.__l2TapGeomCache;      // 清缓存，否则读到上一轮结果
  const s2 = H.collect({});
  const b0 = s2.tap.areas.find((x) => x.draw === 'TouchDrag20');
  eq('★ 退化: 无 SCREENIN 时用 SCREENOF', b0.onScreen, true);
  near('★ 退化: cx 来自 SCREENOF', b0.cx, 999, 1e-9);

  // 两者都没有 ⇒ onScreen=false
  delete window.__L2_SCREENOF;
  delete window.__l2TapGeomCache;
  eq('★ 阴性: 两个出口都没有 ⇒ onScreen=false',
     H.collect({}).tap.areas[0].onScreen, false);
}

// ══════════ ⑥ view 组（★ 真实形态：函数出口）══════════
console.log('\n=== ⑥ view（喂真实形态：函数型 __l2UserZoom）===');
{
  fixture();
  const snap = H.collect({});
  eq('★ view.zoom 是 number 不是 function', typeof snap.view.zoom, 'number');
  near('view.zoom 值', snap.view.zoom, 1, 1e-6);
  eq('offX 是 number', typeof snap.view.offX, 'number');

  // ★ 活对象阴性：改 __l2UserView 必须跟着变
  window.__l2SetUserView = function (patch) {
    Object.assign(window.__l2UserView, patch);
    return window.__l2UserView;
  };
  window.__l2SetUserView({ zoom: 2.5, offX: 13, offY: -7 });
  const s2 = H.collect({});
  near('★ 阴性: 改 zoom ⇒ 2.5', s2.view.zoom, 2.5, 1e-6);
  near('★ 阴性: 改 offX ⇒ 13', s2.view.offX, 13, 1e-6);
  near('★ 阴性: 改 offY ⇒ -7', s2.view.offY, -7, 1e-6);
}

// ══════════ ⑦ skinKey 换皮跟随（★ 审核 S3）══════════
console.log('\n=== ⑦ skinKey 换皮跟随 ===');
{
  fixture({ skinKey: 'skinA' });
  eq('初始 skinKey', H.collect({}).skinKey, 'skinA');
  fixture({ skinKey: 'skinB' });
  eq('★ 阴性: 换皮后 skinKey 跟随到 skinB', H.collect({}).skinKey, 'skinB');

  /* ═══ 2026-12-09 审核补：settings.name 兜底必须有区分力 ═══
     ## 上一版这条测试无效
     ```
     我把 m.__skinKey 删掉，但 makeModel 里 settings.name 也等于 skinC
     ⇒ 即使代码跳过 __skinKey，仍能从 settings.name 拿到 skinC
     ⇒ 变异 M6（跳过模型 __skinKey）没能被抓
     ```
     ## 正确做法：让**只有 settings.name** 有值，别处全空
     ```
     删 m.__skinKey + 删 window.__l2SkinKey + URL 无 ?ship=
     ⇒ 只有 settings.name='skinC' 能给出答案
     ```
  */
  const core = makeCore({ p: 1 }, []);
  const m = makeModel(core, 'idle', 'skinC');
  delete m.__skinKey;                       // 去掉我们的挂载
  m.internalModel.__skinKey = undefined;    // 也去掉 internalModel 上的
  window.__l2ModelRef = () => m;
  delete window.__l2SkinKey;                // 去掉页面函数出口
  eq('★★ settings.name 是唯一来源时可用', H.collect({}).skinKey, 'skinC');

  // 负面：settings.name 也没有 ⇒ 空
  const m2 = makeModel(core, 'idle', 'x');
  delete m2.__skinKey;
  m2.internalModel.__skinKey = undefined;
  delete m2.internalModel.settings.name;
  window.__l2ModelRef = () => m2;
  eq('阴性: 所有来源都没 ⇒ 空串', H.collect({}).skinKey, '');
}

// ══════════ ⑧ rows 引用不被污染（★ 审核 S3）══════════
console.log('\n=== ⑧ rows 浅拷贝 ===');
{
  /* ═══ 2026-12-09 审核补：上一版这条测试无效 ═══
     ```
     上一版最后一行把 __l2RowsOf 换成 `() => ROWS`（每次返回同一数组）
     ⇒ 无论实现有没有 slice，machines 都只读不写 ⇒ 测不到
     ```
     ## 正确做法：让 __l2RowsOf 返回**内部缓存数组**，
       然后检查 collect 的读取过程是否修改了它
     ```
     判据：collect 前后，缓存数组的长度与内容必须不变
     ```
  */
  const cache = ROWS.slice();               // 模拟 KEY2ROWS_CACHE 里的数组
  window.__l2ModelRef = () => makeModel(makeCore({ touch_drag20: 0.5, Param164: 0.25 }, []),
                                        'idle15', 'testmodel');
  window.__l2RowsOf = () => cache;          // 返回**同一个**引用

  const lenBefore = cache.length;
  const snap = H.collect({});
  eq('★ collect 后缓存长度未变', cache.length, lenBefore);
  eq('★ machines 仍读到 2 条', snap.machine.machines.length, 2);

  // 更强：篡改 snapshot 不应影响缓存
  snap.machine.machines.push(['FAKE', 0]);
  eq('★ 篡改 snapshot 不影响缓存', cache.length, lenBefore);
  eq('★ 再 collect 仍 2 条', H.collect({}).machine.machines.length, 2);
}

// ══════════ ⑨ install 与时源 ══════════
console.log('\n=== ⑨ install / 时源 ===');
{
  fixture();
  const fn = H.install();
  eq('install 返回函数', typeof fn, 'function');
  const s1 = fn({});
  eq('__l2Hud 已挂', typeof window.__l2Hud, 'object');
  eq('两次调用返回不同引用', s1 === fn({}), false);

  eq('t 来自 performance.now（1 秒）', H.collect({}).t, 1);
  window.__l2Now = () => 5000;
  eq('阴性: __l2Now 生效 ⇒ t=5', H.collect({}).t, 5);
  delete window.__l2Now;
}

// ══════════ ⑩ 参数注入层（批14-3，对齐 SIREN paramOverride）══════════
console.log('\n=== ⑩ paramOverride（注入层）===');
{
  fixture();
  const OV = H.paramOverride;
  OV.clear();

  eq('初始 size=0', OV.size(), 0);
  eq('空时间 readOverride 返回 count=0',
     (H.readOverride({ core: makeCore({ p: 1 }, []) }) || {}).count, 0);

  // set / entries
  OV.set('touch_drag20', 0.9);
  OV.set('Param164', 0.1);
  eq('set 后 size=2', OV.size(), 2);
  const ents = OV.entries();
  eq('entries 数量', ents.length, 2);
  eq('entries[0].id', ents[0].id, 'touch_drag20');
  near('entries[0].value', ents[0].value, 0.9, 1e-9);
  eq('默认 on=true', ents[0].on, true);

  // apply：真调到 coreModel
  const core = makeCore({ touch_drag20: 0.5, Param164: 0.25 }, []);
  const n = OV.apply(core);
  eq('apply 返回应用条数', n, 2);
  near('apply 后 core 值被压住', core.getParameterValueById('touch_drag20'), 0.9, 1e-6);
  near('apply 后 Param164', core.getParameterValueById('Param164'), 0.1, 1e-6);

  // 阴性：toggle off 后不再 apply
  OV.toggle('touch_drag20', false);
  const core2 = makeCore({ touch_drag20: 0.5, Param164: 0.25 }, []);
  eq('阴性: toggle off 后 apply 1 条', OV.apply(core2), 1);
  near('阴性: off 的参数保持原值', core2.getParameterValueById('touch_drag20'), 0.5, 1e-6);
  near('阴性: on 的参数仍被压', core2.getParameterValueById('Param164'), 0.1, 1e-6);

  // remove
  OV.toggle('touch_drag20', true);
  eq('remove 返回 true', OV.remove('touch_drag20'), true);
  eq('remove 后 size=1', OV.size(), 1);
  eq('阴性: remove 不存在的返回 false', OV.remove('nope'), false);

  // readOverride 的 applied 判定
  const core3 = makeCore({ Param164: 0.1 }, []);
  const ro = H.readOverride({ core: core3 });
  eq('readOverride count', ro.count, 1);
  eq('readOverride[0].missing', ro.list[0].missing, false);
  eq('readOverride[0].applied（值一致 ⇒ true）', ro.list[0].applied, true);

  // 阴性：missing 参数
  OV.set('not_a_param', 5);
  const ro2 = H.readOverride({ core: makeCore({ Param164: 0.1 }, []) });
  const miss = ro2.list.find(function (x) { return x.id === 'not_a_param'; });
  eq('阴性: 不存在的参数 missing=true', miss.missing, true);
  OV.clear();
  eq('clear 后 size=0', OV.size(), 0);
}

// ══════════ ⑪ 全参数清单 ══════════
console.log('\n=== ⑪ paramList ===');
{
  const core = makeCore({ a: 1, b: 2 }, []);
  // 造 _model.parameters（真 Cubism 结构）
  core._model = {
    parameters: {
      ids: ['ParamA', 'ParamB'],
      minimumValues: [-1, 0],
      maximumValues: [1, 2],
      defaultValues: [0, 1],
    },
  };
  const pl = H.readParamList({ core: core });
  eq('paramList count', pl.count, 2);
  eq('paramList[0].id', pl.list[0].id, 'ParamA');
  near('paramList[0].min', pl.list[0].min, -1, 1e-6);
  near('paramList[0].max', pl.list[0].max, 1, 1e-6);
  near('paramList[1].def', pl.list[1].def, 1, 1e-6);

  // 阴性：无 _model
  eq('阴性: 无 _model 返回空', H.readParamList({ core: makeCore({}, []) }).count, 0);
}

// ══════════ ⑫ 强播入口 ══════════
console.log('\n=== ⑫ play（强播）===');
{
  fixture();
  const pl = H.readPlay({});
  eq('clips 非空', pl.count > 0, true);
  eq('clips 去重（idle 只出现一次）',
     pl.clips.filter(function (x) { return x === 'idle'; }).length, 1);
  eq('canRun=true（__l2play 存在）', pl.canRun, true);

  // 阴性：无 __l2play
  const saved = window.__l2play;
  delete window.__l2play;
  eq('阴性: 无 __l2play ⇒ canRun=false', H.readPlay({}).canRun, false);
  const r = H.runPlay('idle');
  eq('阴性: runPlay 失败返回 ok=false', r.ok, false);
  eq('阴性: 错误信息含 no __l2play', r.err, 'no __l2play');

  // 恢复并验证走页面 play（不绕过 stateApply）
  let calledWith = null;
  window.__l2play = function (n, i) { calledWith = [n, i]; return true; };
  const r2 = H.runPlay('touch_drag8');
  eq('runPlay 返回 ok', r2.ok, true);
  eq('runPlay 调到页面的 __l2play', calledWith, ['touch_drag8', 0]);
  if (saved) window.__l2play = saved; else delete window.__l2play;
}

// ══════════ ⑬ 调色板（诚实 null）══════════
console.log('\n=== ⑬ palette ===');
{
  fixture();
  /* 2026-12-10 批15 审计更正：
     l2d_ambient.js 里已有完整调色板（l2PaletteMount/Tick/Cycle + L2PALETTE），
     只是从未暴露到 window ⇒ 上一版注释写「页面无色轴状态机」是错的。
     现在页面已加 __l2PaletteState 出口。 */
  eq('无出口 ⇒ 诚实返回 null', H.readPalette({}), null);

  // 有出口 ⇒ 读到真状态 + 补上 cycle/reset 回调
  let cycled = null, resetCalled = false;
  window.__l2PaletteState = function () {
    return { axes: 4, axisIds: ['touch_drag11', 'touch_drag12'],
             panelIdx: 2, values: { touch_drag11: 0.5 }, model: 'testmodel',
             count: 1 };
  };
  window.__l2PaletteCycle = function (id) { cycled = id; return true; };
  window.__l2PaletteReset = function () { resetCalled = true; return true; };

  const p = H.readPalette({});
  eq('★ 有出口 ⇒ 读到 axes=4', p.axes, 4);
  eq('★ axisIds', p.axisIds.length, 2);
  eq('★ panelIdx', p.panelIdx, 2);
  eq('★ values 条数', p.count, 1);
  eq('★ cycle 回调存在', typeof p.cycle, 'function');
  eq('★ reset 回调存在', typeof p.reset, 'function');
  eq('★ cycle 转发到页面', p.cycle('touch_drag11'), true);
  eq('★ cycle 真的被调用', cycled, 'touch_drag11');
  eq('★ reset 转发到页面', p.reset(), true);
  eq('★ reset 真的被调用', resetCalled, true);

  // 阴性：页面出口抛错 ⇒ 返回 null 不崩
  window.__l2PaletteState = function () { throw new Error('boom'); };
  eq('阴性: 出口抛错 ⇒ 返回 null', H.readPalette({}), null);

  delete window.__l2PaletteState;
  delete window.__l2PaletteCycle;
  delete window.__l2PaletteReset;
}

// ══════════ ⑭ _segValueAt 分段类型（审核 M1/M2 回归）══════════
console.log('\n=== ⑭ _segValueAt 分段类型 ===');
{
  /* ## 审核实测的两处错（2026-12-10）
     ```
     ① Bezier 用 nextI = i+6 ⇒ 读到 c2v 当 t1
        bez=[0,0,1, 0.25,10, 0.75,20, 1,30]
        F(0.5)=0.025（应≈15）、F(1)=0.05（应=30）
     ② segType 3 按线性算，实际是反阶梯（区间内取末值）
        ist=[0,5,3, 1,9]  F(0.5)=7（应为 9）
     ```
  */
  const F = H._segValueAt;

  // ① 线性（segType 0）
  const lin = [0, 0, 0, 1, 10];
  near('线性 t=0', F(lin, 0), 0, 1e-9);
  near('线性 t=0.5', F(lin, 0.5), 5, 1e-9);
  near('线性 t=1', F(lin, 1), 10, 1e-9);

  // ② 常量（长度 2）
  const cst = [0, 7];
  near('常量 t=0', F(cst, 0), 7, 1e-9);
  near('常量 t=99', F(cst, 99), 7, 1e-9);

  // ③ ★ Bezier（segType 1，9 元）：t1 必须在 i+7
  const bez = [0, 0, 1, 0.25, 10, 0.75, 20, 1, 30];
  /* 2026-12-10 批17：精确二分求解在端点有 ~1e-6 残差（24 次迭代）*/
  near('★ Bezier t=0', F(bez, 0), 0, 1e-4);
  near('★ Bezier t=1 ⇒ 末值 30（上一版得 0.05）', F(bez, 1), 30, 1e-4);
  /* 2026-12-10 批17：现在委托 L2DMotion._l2SampleCurve 做**精确二分求解**，
     不再是端点线性近似 ⇒ 容差 1e-4（二分 24 次迭代的固有精度）*/
  near('★ Bezier t=0.5 ⇒ 精确解 15（上一版近似得 0.025）',
       F(bez, 0.5), 15, 1e-4);

  // ④ ★ 反阶梯（segType 3）：区间内取末值 v1
  const ist = [0, 5, 3, 1, 9];
  near('★ 反阶梯 t=0 ⇒ 末值 9（上一版得 7）', F(ist, 0), 9, 1e-9);
  near('★ 反阶梯 t=0.5 ⇒ 末值 9', F(ist, 0.5), 9, 1e-9);

  // ⑤ 阶梯（segType 2）：区间内取起值 v0
  const stp = [0, 5, 2, 1, 9];
  near('阶梯 t=0 ⇒ 起值 5', F(stp, 0), 5, 1e-9);
  near('阶梯 t=0.5 ⇒ 起值 5', F(stp, 0.5), 5, 1e-9);

  // ⑥ 多段：线性 + 线性
  const multi = [0, 0, 0, 1, 10, 0, 2, 0];
  near('多段 t=0.5（第一段）', F(multi, 0.5), 5, 1e-9);
  near('多段 t=1.5（第二段）', F(multi, 1.5), 5, 1e-9);
  near('多段 t=3（超末段取末值）', F(multi, 3), 0, 1e-9);

  // ⑦ 阴性：改 bez 的 v1 必须变
  const bez2 = bez.slice();
  bez2[8] = 99;
  eq('★ 阴性: 改 Bezier 末值 ⇒ 结果变',
     F(bez2, 1) !== F(bez, 1), true);
}

console.log('\n' + '='.repeat(64));
console.log('SUMMARY pass=' + pass + ' fail=' + fail);
console.log('='.repeat(64));
process.exit(fail ? 1 : 0);
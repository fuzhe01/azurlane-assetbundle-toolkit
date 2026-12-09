/**
 * l2d_sim.js — 全管线 Node 仿真 harness（S15 采纳）
 *
 * ═══ 采纳来源 ═══
 *   SIREN `scripts/tests/helpers/sim.mjs`（见 docs/SIREN_ADOPTIONS.md S15）
 *   原注释：「全管线仿真 harness：真实 InteractionRuntime + DragOrchestrator +
 *            createActions 代码 + 真实 moc3 参数表 + 真实 motion3 采样，
 *            在 node 里按 60fps 复现 viewer 的帧循环。」
 *
 * ═══ 与 SIREN 的关键差异 ═══
 * ```
 * SIREN：`import` 自己的 src/ 模块（ES module + Vue）
 * 我们：  17 个模块是普通 <script>，挂在 global.L2DXxx = { createXxx }
 *        ⇒ 用 vm + 假 window 加载，**不改模块本身**
 *        ⇒ 模块本来就是依赖注入设计（getRows/setT3Hold/... 都是 deps 传入）
 *        ⇒ 天生适合在 Node 里装配
 * ```
 *
 * ═══ 能仿真什么 / 不能仿真什么 ═══
 * ```
 * ✅ 能：参数读写 / 状态切换 / 冷却判定 / type 分派 / 目标值平滑 / relation 联动
 * ❌ 不能：几何（drawable 顶点）/ 物理 / 渲染 —— 这些要真模型或真浏览器
 * ```
 *
 * ═══ 为什么值得 ═══
 * ```
 * 本会话 CDP 崩了十几次，每次探针重写。
 * 有了它，页面逻辑可在 Node 里跑，覆盖率提升且不受 CDP 影响。
 * ```
 */
'use strict';

const fs = require('fs');
const path = require('path');
const vm = require('vm');

const ROOT = path.resolve(__dirname, '..', '..', '..');
const SRC = path.join(ROOT, 'gallery_src');

/** 我们要加载的模块（按依赖顺序，被依赖的在前） */
const MODULES = [
  'l2d_util.js',
  'l2d_rows.js',
  'l2d_motion.js',
  'l2d_target.js',
  'l2d_trigger.js',
  'l2d_typejudge.js',
  'l2d_relation.js',
  'l2d_look.js',
  'l2d_slider.js',
  'l2d_split.js',
  'l2d_clickresp.js',
];

/**
 * 创建一个可执行我们 l2d 模块的 sandbox。
 * @param {Object} opts
 *   extraGlobals  额外注入的全局（如 ASSET_VER）
 * @returns {Object} sandbox（含 L2DUtil / L2DTarget / ... 等命名空间）
 */
function createSandbox(opts) {
  opts = opts || {};

  // 极简 window / document / performance —— 模块只在求值时读少量全局
  const sandbox = {
    console,
    setTimeout, clearTimeout, setInterval, clearInterval,
    Promise, Date, Math, JSON, String, Number, Boolean, Array, Object, Error,
    parseInt, parseFloat, isNaN, isFinite, encodeURIComponent, decodeURIComponent,
    // 可控时钟（S11）
    __l2Now: () => sandbox.__clockMs || 0,
    __clockMs: 0,
    performance: { now: () => sandbox.__clockMs || 0 },
    // localStorage stub（S13）
    localStorage: (() => {
      const m = new Map();
      return {
        getItem: (k) => (m.has(k) ? m.get(k) : null),
        setItem: (k, v) => m.set(k, String(v)),
        removeItem: (k) => m.delete(k),
        clear: () => m.clear(),
      };
    })(),
    // 页面出口占位
    document: {
      getElementById: () => null,
      querySelector: () => null,
      addEventListener: () => {},
      createElement: () => ({ style: {}, appendChild: () => {} }),
    },
    requestAnimationFrame: (fn) => setTimeout(() => fn(sandbox.__clockMs || 0), 0),
    cancelAnimationFrame: (id) => clearTimeout(id),
    ASSET_VER: 'sim',
  };

  // 额外全局
  if (opts.extraGlobals) {
    for (const k of Object.keys(opts.extraGlobals)) sandbox[k] = opts.extraGlobals[k];
  }

  // 模块用 `(function(global){ ... })(typeof self !== 'undefined' ? self : this)`
  // ⇒ 把 self 指向 sandbox，模块就会写到 sandbox 上
  sandbox.self = sandbox;
  sandbox.window = sandbox;
  sandbox.globalThis = sandbox;

  vm.createContext(sandbox);
  return sandbox;
}

/**
 * 在 sandbox 里加载指定模块。
 * @param {Object} sandbox
 * @param {string[]} names  模块文件名（不含路径）
 * @returns {{loaded:string[], failed:Object}}
 */
function loadModules(sandbox, names) {
  const loaded = [];
  const failed = {};
  for (const n of names) {
    const p = path.join(SRC, n);
    if (!fs.existsSync(p)) { failed[n] = 'FILE_MISSING'; continue; }
    try {
      const code = fs.readFileSync(p, 'utf8');
      vm.runInContext(code, sandbox, { filename: n, timeout: 5000 });
      loaded.push(n);
    } catch (e) {
      failed[n] = String(e && e.message || e).slice(0, 200);
    }
  }
  return { loaded, failed };
}

/**
 * 创建仿真管线：加载全部模块 + 提供 step / click / trace 原语。
 *
 * @param {Object} opts
 *   rows        配置行（ship_l2d_map 里某模型的行数组）
 *   skinKey     模型 key
 *   params      初始参数 { id: value }
 *   dt          步长（默认 1/60）
 *   modules     只加载指定模块（默认全部）
 * @returns {Object}
 */
function createSim(opts) {
  opts = opts || {};
  const dt = typeof opts.dt === 'number' ? opts.dt : 1 / 60;
  const skinKey = opts.skinKey || 'sim_model';
  const rows = opts.rows || [];

  const sb = createSandbox();

  // ── 假 coreModel（S13）
  const core = (function makeCore(params) {
    const ids = Object.keys(params);
    const values = ids.map((k) => params[k]);
    return {
      _ids: ids, _values: values,
      getParameterCount: () => ids.length,
      getParameterIndex: (id) => ids.indexOf(id),
      getParameterValueByIndex: (i) => values[i],
      getParameterValueById: (id) => {
        const i = ids.indexOf(id);
        return i < 0 ? 0 : values[i];
      },
      setParameterValueByIndex: (i, v) => { values[i] = v; },
      setParameterValueById: (id, v) => {
        const i = ids.indexOf(id);
        if (i >= 0) values[i] = v;
      },
      snapshot() {
        const o = {};
        for (let i = 0; i < ids.length; i++) o[ids[i]] = values[i];
        return o;
      },
    };
  })(opts.params || {});

  sb.__simCore = core;
  sb.__simRows = rows;
  sb.__simSkin = skinKey;

  // ── 加载模块
  const res = loadModules(sb, (opts.modules || MODULES).slice());

  // ── 时间推进
  let t = 0;
  const trace = [];     // { t, event/params }
  function step(n) {
    n = n || 1;
    for (let i = 0; i < n; i++) {
      t += dt;
      sb.__clockMs = t * 1000;
    }
    return t;
  }
  function advance(seconds) {
    const frames = Math.round(seconds / dt);
    return step(frames);
  }

  return {
    sandbox: sb,
    core,
    rows,
    skinKey,
    dt,
    loaded: res.loaded,
    failed: res.failed,
    /** 当前时间（秒） */
    now: () => t,
    /** 推进 n 帧 */
    step,
    /** 推进 seconds 秒 */
    advance,
    /** 读参数快照 */
    snapshot: () => core.snapshot(),
    /** 读单参数 */
    param: (id) => core.getParameterValueById(id),
    /** 写单参数 */
    setParam: (id, v) => core.setParameterValueById(id, v),
    /** 模块命名空间 */
    ns: (name) => sb[name],
    trace,
    /** 记一帧（供 diffTraces 用） */
    record(extra) {
      trace.push(Object.assign({ t: Number(t.toFixed(6)), params: core.snapshot() },
                               extra || {}));
    },
  };
}

module.exports = { createSandbox, loadModules, createSim, MODULES };
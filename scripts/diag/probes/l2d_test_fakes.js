/**
 * l2d_test_fakes.js — 假模型 / 假 coreModel（Node 测试用）
 *
 * ═══ 采纳来源 ═══
 *   SIREN `scripts/tests/helpers/fakes.mjs`（见 docs/SIREN_ADOPTIONS.md S13）
 *   原注释：「假模型工厂：node 下给 InteractionRuntime / loadAmbient 等当模型桩。
 *            只实现各运行时实际调用的 coreModel 接口；参数下标 = 声明顺序。」
 *
 * ═══ 为什么我们也要这个 ═══
 *   我们所有 L2D 测试都要真浏览器 + 真模型（CDP 一崩就全废，本会话崩了十几次）
 *   ⇒ 有假 coreModel 后，页面逻辑（参数写入/状态切换/冷却判定）可以在 Node 里单测
 *   ⇒ 覆盖率提升，且不受 CDP 影响
 *
 * ═══ 注意 ═══
 *   假 coreModel 只覆盖「参数读写」这一层。
 *   几何（drawable 顶点）、物理、渲染仍需真模型或真浏览器。
 */
(function (root, factory) {
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.L2DTestFakes = api;
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  /**
   * Node 无 localStorage，stub 一个内存版。
   * 我们的 l2d_target / l2d_trigger 会用到。
   */
  function stubLocalStorage() {
    const store = new Map();
    const g = typeof globalThis !== 'undefined' ? globalThis : this;
    g.localStorage = {
      getItem: (k) => (store.has(k) ? store.get(k) : null),
      setItem: (k, v) => store.set(k, String(v)),
      removeItem: (k) => store.delete(k),
      clear: () => store.clear(),
      get length() { return store.size; },
    };
    return store;
  }

  /**
   * 假 Cubism coreModel。
   * @param {Object} params 参数表 { 参数id: { default, min, max, value? } }
   * @param {Object} opts   { opacities: [不透明度...] }  给定时附带 getDrawableOpacity
   */
  function makeCoreModel(params, opts) {
    params = params || {};
    opts = opts || {};
    const ids = Object.keys(params);
    const values = ids.map((id) => {
      const p = params[id];
      return p && typeof p.value === 'number' ? p.value
        : (p && typeof p.default === 'number' ? p.default : 0);
    });

    const core = {
      _ids: ids,
      _values: values,

      getParameterCount: () => ids.length,
      getParameterIndex: (id) => ids.indexOf(id),
      getParameterDefaultValue: (i) => {
        const p = params[ids[i]];
        return p && typeof p.default === 'number' ? p.default : 0;
      },
      getParameterMinimumValue: (i) => {
        const p = params[ids[i]];
        return p && typeof p.min === 'number' ? p.min : 0;
      },
      getParameterMaximumValue: (i) => {
        const p = params[ids[i]];
        return p && typeof p.max === 'number' ? p.max : 1;
      },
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

      /** 快照（便于断言） */
      snapshot() {
        const o = {};
        for (let i = 0; i < ids.length; i++) o[ids[i]] = values[i];
        return o;
      },
      /** 批量重置到 default */
      reset() {
        for (let i = 0; i < ids.length; i++) {
          const p = params[ids[i]];
          values[i] = p && typeof p.default === 'number' ? p.default : 0;
        }
      },
    };

    if (opts.opacities) {
      core.getDrawableOpacity = (i) => opts.opacities[i] || 0;
      core.getDrawableCount = () => opts.opacities.length;
    }
    return core;
  }

  /**
   * 假 pixi Live2DModel。
   * @param {Object} core     makeCoreModel 的产物
   * @param {Object} opts     { motions, hitAreas, idleGroup }
   *
   * `_played` 记录所有 motion 调用，便于断言「播了哪个组」
   */
  function makeModel(core, opts) {
    opts = opts || {};
    return {
      _played: [],

      internalModel: {
        coreModel: core,
        settings: { motions: opts.motions || {} },
        hitAreas: opts.hitAreas || {},
        motionManager: {
          groups: { idle: opts.idleGroup || 'idle' },
          state: { currentGroup: opts.idleGroup || 'idle', currentIndex: 0 },
          definitions: opts.motions || {},
          on() {},
        },
      },

      motion(group, index, priority) {
        this._played.push({ group, index, priority });
        this.internalModel.motionManager.state.currentGroup = group;
        return true;
      },

      /** 断言辅助：最近一次播放的组 */
      lastPlayed() {
        return this._played.length ? this._played[this._played.length - 1] : null;
      },
      /** 断言辅助：是否播放过某组 */
      playedGroup(g) {
        return this._played.some((x) => x.group === g);
      },
    };
  }

  return { stubLocalStorage, makeCoreModel, makeModel };
});
/**
 * l2d_test_trace.js — 逐帧 trace 记录与差异定位
 *
 * ═══ 采纳来源 ═══
 *   SIREN `scripts/tests/helpers/trace.mjs`（见 docs/SIREN_ADOPTIONS.md S12）
 *   原注释：「逐帧 trace 记录与差异定位。trace 是测试产物，不依赖浏览器或测试框架，
 *            可直接 JSON.stringify 保存为 Unity/Web 对照样本。」
 *
 * ═══ 为什么我们也要这个 ═══
 *   2026-12-09 本会话我一直手工比对：
 *     · 多次 ev() 读 group / Param164 / cell.val / core
 *     · 用眼睛找「第几帧变了」
 *   ⇒ trace 一次采集全部，diffTraces 直接指出「第 N 帧哪个参数差多少」
 *
 * ═══ 与 SIREN 的差异（适配我们）═══
 *   SIREN 的 frame() 接收 runtime/orch 对象（它有完整对象模型）。
 *   我们是普通脚本，没有这些对象 ⇒ frame() 接收**已提取好的快照**：
 *     { time, group, params: {id: value}, states: {...}, events: [...] }
 *   diffTraces 的判据与 SIREN 一致：clip 不同 / 参数差 > epsilon。
 */
(function (root, factory) {
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.L2DTestTrace = api;
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  /**
   * @param {Object} opts
   *   parameterIds  关心的参数 id 列表（只记录这些）
   *   maxFrames     上限（默认 60000）
   *   fixed         固定小数位（默认 6）
   */
  function createTrace(opts) {
    opts = opts || {};
    const parameterIds = opts.parameterIds || [];
    const maxFrames = opts.maxFrames || 60000;
    const N = typeof opts.fixed === 'number' ? opts.fixed : 6;
    const frames = [];
    const events = [];

    function round(v) {
      return typeof v === 'number' ? Number(v.toFixed(N)) : v;
    }

    return {
      frames,
      events,

      /** 记一个离散事件（点击/状态切换等） */
      event(type, data) {
        events.push(Object.assign({ type, at: frames.length }, data || {}));
      },

      /**
       * 记一帧。
       * @param {Object} snap
       *   time    秒
       *   dt      本帧步长（可选）
       *   group   当前动作组（可选）
       *   params  { 参数id: 值 }
       *   states  { 任意状态字段 }（可选，如 trigLock / coolUntil / cell）
       */
      frame(snap) {
        if (frames.length >= maxFrames) return;
        snap = snap || {};
        const params = {};
        const src = snap.params || {};
        for (let i = 0; i < parameterIds.length; i++) {
          const id = parameterIds[i];
          params[id] = round(src[id]);
        }
        frames.push({
          frame: frames.length,
          time: round(snap.time),
          dt: snap.dt == null ? null : round(snap.dt),
          group: snap.group == null ? null : snap.group,
          params,
          states: snap.states || null,
        });
      },

      /** 导出（可直接 JSON.stringify 落盘做 golden 样本） */
      toJSON() {
        return { version: 1, parameterIds, frames, events };
      },
    };
  }

  /**
   * 对比两个 trace，返回差异列表。
   * @param {Object} actual    实跑 trace（createTrace 的产物或 toJSON 结果）
   * @param {Object} expected  golden trace
   * @param {Object} opts      { epsilon, maxDiffs, compareStates }
   *
   * ## compareStates 默认行为（2026-12-09 审核修复）
   * ```
   * 旧：默认 compareStates = []  ⇒ states 完全不比
   * 审核指出的风险：
   *   项目里 trigLock / coolUntil / cell 这类冷却/状态量
   *   正是"同一操作两次读数不同"的根因
   *   用默认调用做回归 ⇒ 状态层漂移全部测不到，返回"✅ 无差异"
   *
   * 新：默认 **'auto'** = 两侧 states 键的并集（自动比对所有出现过的键）
   *     显式传 [] 才完全不比；传具体数组则只比那些键
   * ```
   */
  function diffTraces(actual, expected, opts) {
    opts = opts || {};
    const epsilon = typeof opts.epsilon === 'number' ? opts.epsilon : 1e-5;
    const maxDiffs = opts.maxDiffs || 20;
    let compareStates = opts.compareStates;

    const A = actual.frames || [];
    const E = expected.frames || [];
    const diffs = [];
    const n = Math.max(A.length, E.length);

    // 计算 auto 的 states 键
    if (compareStates === undefined || compareStates === 'auto') {
      const keys = new Set();
      for (let i = 0; i < n; i++) {
        const a = A[i], e = E[i];
        if (a && a.states) Object.keys(a.states).forEach((k) => keys.add(k));
        if (e && e.states) Object.keys(e.states).forEach((k) => keys.add(k));
      }
      compareStates = Array.from(keys);
    }
    if (!Array.isArray(compareStates)) compareStates = [];

    for (let i = 0; i < n && diffs.length < maxDiffs; i++) {
      const a = A[i];
      const e = E[i];

      if (!a || !e) {
        diffs.push({
          frame: i,
          field: 'frame',
          actual: a ? 'present' : null,
          expected: e ? 'present' : null,
        });
        continue;
      }

      // ① 动作组
      if (a.group !== e.group) {
        diffs.push({ frame: i, field: 'group', actual: a.group, expected: e.group });
        if (diffs.length >= maxDiffs) break;
      }

      // ② 参数
      const ids = new Set([
        ...Object.keys(a.params || {}),
        ...Object.keys(e.params || {}),
      ]);
      for (const id of ids) {
        const av = (a.params || {})[id];
        const ev = (e.params || {})[id];
        if (typeof av !== 'number' || typeof ev !== 'number'
            || Math.abs(av - ev) > epsilon) {
          diffs.push({
            frame: i,
            field: 'params.' + id,
            actual: av === undefined ? null : av,
            expected: ev === undefined ? null : ev,
          });
          if (diffs.length >= maxDiffs) break;
        }
      }
      if (diffs.length >= maxDiffs) break;

      // ③ 指定状态字段
      for (let k = 0; k < compareStates.length; k++) {
        const key = compareStates[k];
        const av = a.states ? a.states[key] : undefined;
        const ev = e.states ? e.states[key] : undefined;
        const same = JSON.stringify(av) === JSON.stringify(ev);
        if (!same) {
          diffs.push({
            frame: i,
            field: 'states.' + key,
            actual: av === undefined ? null : av,
            expected: ev === undefined ? null : ev,
          });
          if (diffs.length >= maxDiffs) break;
        }
      }
    }

    return diffs;
  }

  /** 人读格式（写进文档/终端） */
  function formatDiffs(diffs, opts) {
    opts = opts || {};
    const limit = opts.limit || 20;
    if (!diffs.length) return '✅ 无差异';
    const out = ['⚠️ ' + diffs.length + ' 处差异：'];
    for (let i = 0; i < Math.min(diffs.length, limit); i++) {
      const d = diffs[i];
      out.push('  f' + d.frame + '  ' + d.field
        + '  actual=' + JSON.stringify(d.actual)
        + '  expected=' + JSON.stringify(d.expected));
    }
    if (diffs.length > limit) out.push('  …（还有 ' + (diffs.length - limit) + ' 处）');
    return out.join('\n');
  }

  return { createTrace, diffTraces, formatDiffs };
});
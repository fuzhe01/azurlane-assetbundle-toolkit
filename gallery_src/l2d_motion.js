/* ============================================================
 * l2d_motion.js — Live2D 动作曲线的纯函数层
 *
 * 拆分动机（2026-12-06，对照 SIREN `l2d/motion/patches.js` + `l2d/fx/ambient.js`）：
 *   原 `renderLive2D` 里这三个都是**零/窄依赖的纯函数**：
 *     normalizeCurveTargetOrder  曲线按 Target 分组排序（SIREN patches.js:13-40 同款补丁）
 *     curveId                    取 curve.Id（string 或 {string}）
 *     _l2bez / _l2SampleCurve    三次贝塞尔 + 曲线段求值（SIREN ambient.js 同式）
 *
 * ⚠️ **刻意不拆**（引用面宽，见 WF-69）：
 *   `play`（107 处引用，播放中枢）、`_curveSetOf`（12）、`isPlayingNonIdle`（16）、
 *   `applyBreathFor`（9）、`pickAction`（5）、`_playingNow`（4）、`_inActionNow`（4）。
 *
 * 依赖契约：本模块零依赖（纯函数），不读 window / 不读 core。
 * ============================================================ */
(function (global) {
  'use strict';

  /* 曲线 Target 求值分段顺序。
     内核按类型顺序遍历（Model→Parameter→PartOpacity 各一个循环，遇类型切换即停），
     数组内目标混排时其后所有同型曲线整体失去求值 ⇒ 必须排序。 */
  const TARGET_ORDER = { Model: 0, Parameter: 1, PartOpacity: 2 };

  /* 取 curve.Id（兼容 string 与 {string} 两种形态） */
  const curveId = (c) => { const i = c && c.Id; return typeof i === 'string' ? i : (i && i.string) || null; };

  /* 曲线按 Target 分组排序（稳定排序，同目标内相对次序不变）。
     ⚠️ Meta.Curves 是同一数组的镜像，必须同步替换，否则文件内两份表不一致。 */
  const normalizeCurveTargetOrder = (data) => {
    try {
      /* 消融对照开关：?curvesort=0 或 window.__l2CurveSortOff=1 关闭排序 */
      if (global.__l2CurveSortOff === 1 || /[?&]curvesort=0/.test(location.search)) return data;
      const curves = data && data.Curves;
      if (!curves || !curves.length) return data;
      let lastRank = -1, needSort = false;
      for (const curve of curves) {
        const rank = TARGET_ORDER[curve.Target] !== undefined ? TARGET_ORDER[curve.Target] : TARGET_ORDER.Parameter;
        if (rank < lastRank) { needSort = true; break; }
        lastRank = rank;
      }
      if (!needSort) return data;                      /* 已分组 ⇒ 原样返回，不动数据 */
      const sorted = [...curves].sort((a, b) => {
        const ra = TARGET_ORDER[a.Target] !== undefined ? TARGET_ORDER[a.Target] : TARGET_ORDER.Parameter;
        const rb = TARGET_ORDER[b.Target] !== undefined ? TARGET_ORDER[b.Target] : TARGET_ORDER.Parameter;
        return ra - rb;
      });
      data.Curves = sorted;
      if (Array.isArray(data.Meta && data.Meta.Curves)) data.Meta.Curves = sorted;
      try { global.__l2CurveReordered = (global.__l2CurveReordered || 0) + 1; } catch (e) {}
    } catch (e) {}
    return data;
  };

  /* 三次贝塞尔 B(s)，与 SIREN ambient.js 同式 */
  function _l2bez(a, b, c, d, s) { const u = 1 - s; return u * u * u * a + 3 * u * u * s * b + 3 * u * s * s * c + s * s * s * d; }

  /* 单条曲线在 t 时刻的值（段类型 0线性 / 1贝塞尔 / 2阶跃 / 3反阶跃） */
  function _l2SampleCurve(seg, t) {
    let time = seg[0], value = seg[1];
    for (let i = 2; i < seg.length;) {
      const type = seg[i];
      if (type === 1) {
        const t1 = seg[i + 5], v1 = seg[i + 6];
        if (t <= t1) {
          /* 二分求 x(s)=t 的 s，再取 y(s) */
          let lo = 0, hi = 1;
          for (let k = 0; k < 24; k++) {
            const s = (lo + hi) / 2;
            if (_l2bez(time, seg[i + 1], seg[i + 3], t1, s) < t) lo = s; else hi = s;
          }
          const s = (lo + hi) / 2;
          return _l2bez(value, seg[i + 2], seg[i + 4], v1, s);
        }
        time = t1; value = v1; i += 7;
      } else {
        const t1 = seg[i + 1], v1 = seg[i + 2];
        if (t <= t1) {
          if (type === 0) return (t1 === time) ? v1 : value + ((v1 - value) * (t - time)) / (t1 - time);
          return (type === 3) ? v1 : value;
        }
        time = t1; value = v1; i += 3;
      }
    }
    return value;
  }

  global.L2DMotion = { TARGET_ORDER, curveId, normalizeCurveTargetOrder, _l2bez, _l2SampleCurve, _version: 1 };
})(typeof window !== 'undefined' ? window : globalThis);
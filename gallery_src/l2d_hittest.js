/* ============================================================
 * l2d_hittest.js — Live2D 命中判定的独立几何模块
 *
 * 拆分动机（2026-12-06，对照 SIREN `src/interaction/hitTest.js`）：
 *   原 `renderLive2D` 是 16070 行的单函数，命中判定这组逻辑
 *   （triIn / triArea / geomOf / visOf / hitAll / dpIndexOf / hitAt）
 *   内聚且对外依赖少，SIREN 把它们独立成 hitTest.js。
 *   本模块先承载其中的**纯几何部分**，后续逐步扩容。
 *
 * 设计原则：
 *   1. 零全局依赖：所有外部数据通过参数传入，不读 window / 不读闭包。
 *   2. 纯函数优先：triIn / triArea 无状态、可单测。
 *   3. 渐进扩容：每抽一组先验证再抽下一组（项目「先小样本后全量」规则）。
 *
 * 判据口径（继承原实现，勿改数值）：
 *   - triIn 容差 -0.02 / 1.04：吸收派发事件间隙的呼吸物理位移
 *   - triArea 用于多命中时的「面积最小优先」候选排序（原逻辑）
 * ============================================================ */
(function (global) {
  'use strict';

  /* 点在三角形内（重心坐标，含边界容差）
     a/b/c 为 [x,y] 数组；容差 pad 默认 0.02 吸收事件派发间隙的位移。 */
  const triIn = (x, y, a, b, c, pad) => {
    const d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1]);
    if (Math.abs(d) < 1e-12) return false;
    const l = ((b[1] - c[1]) * (x - c[0]) + (c[0] - b[0]) * (y - c[1])) / d;
    const m = ((c[1] - a[1]) * (x - c[0]) + (a[0] - c[0]) * (y - c[1])) / d;
    const p = (pad === undefined) ? 0.02 : pad;
    return l >= -p && m >= -p && (l + m) <= 1 + p * 2;
  };

  /* 三角形面积（绝对值） */
  const triArea = (a, b, c) =>
    Math.abs((b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])) / 2;

  global.L2DHit = { triIn, triArea, _version: 1 };
})(typeof window !== 'undefined' ? window : globalThis);

/* ============================================================
 * l2d_slider.js — 滑杆型参数互动区
 *
 * 拆分动机（2026-12-07，对照 SIREN `interaction/slider.js`）：
 *   原 `renderLive2D` 里的滑杆组四个函数构成完整一条链：
 *     stateIsSlider  该行是否滑杆型（mode==='slider'）
 *     sliderBegin    按下：记 v0/x0 与初始值
 *     sliderMove     移动：按 240px 满量程换算并夹到 [offV, onV]
 *     sliderEnd      松手：清 _sl
 *
 * **状态全在行对象 `t` 上**（`t._sl` / `t._on` / `t._offV` / `t._onV`），
 *   不是闭包变量 ⇒ 只需注入 `getCore`，无需任何 setter。
 *
 * 依赖契约：
 *   getCore() -> coreModel
 * ============================================================ */
(function (global) {
  'use strict';

  function createSlider(deps) {
    const D = deps || {};
    const getCore = D.getCore || (() => null);

    /* 该行是否滑杆型 */
    const stateIsSlider = t => !!(t && t.mode === 'slider');

    /* 按下：记起点值与起点 x */
    const sliderBegin = (t, cx) => {
      const core = getCore();
      t._sl = { v0: core.getParameterValueById(t.id), x0: cx };
      t._on = core.getParameterValueById(t.id);
    };

    /* 移动：240px 满量程换算（真源同式），夹到 [offV, onV] */
    const sliderMove = (t, cx) => {
      if (!t._sl) return;
      const v = Math.max(t._offV, Math.min(t._onV,
        t._sl.v0 + (cx - t._sl.x0) / 240 * (t._onV - t._offV)));
      t._on = v;
      getCore().setParameterValueById(t.id, v);
      const pill = document.getElementById('l2Hit');
      if (pill) pill.textContent = (t.label || t.id) + ' ▸ ' + v.toFixed(1);
    };

    /* 松手：清拖动中间态 */
    const sliderEnd = t => { if (t && t._sl) { t._sl = null; } };

    return { stateIsSlider, sliderBegin, sliderMove, sliderEnd };
  }

  global.L2DSlider = { createSlider, _version: 1 };
})(typeof window !== 'undefined' ? window : globalThis);
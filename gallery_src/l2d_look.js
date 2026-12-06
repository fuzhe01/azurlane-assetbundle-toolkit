/* ============================================================
 * l2d_look.js — 视线 / 陀螺跟随（每帧参数计算）
 *
 * 拆分动机（2026-12-07，对照 SIREN `l2d/interaction/lookFollow.js`）：
 *   原 `renderLive2D` 里的三个短函数构成一组：
 *     _lookWrite    写视线参数（优先走 paramExec 的 P 档，否则直写 + 同步 _savedParameters）
 *     _lookValsNow  按 look 表算当前视线目标值
 *     _gyroValsNow  按 gyro 表算当前陀螺目标值
 *   它们只依赖 **归一化鼠标位置 `eyeT`**（-1..1）+ 模型元数据表。
 *
 * 依赖契约（全部 getter，延迟求值）：
 *   getEye()        -> {x, y}  归一化鼠标位置（**共享状态，必须交引用**）
 *   getLookTable()  -> 当前 look 表（window.__l2LookTableNow 优先，否则 LOOK_DEFAULT）
 *   getDefaultLook()-> LOOK_DEFAULT
 *   getGyroTable()  -> 当前 gyro 表
 *   isViaPE()       -> 是否走 paramExec 通道（?lookviape=1）
 *   getCore()       -> 可选，写参数用
 *
 * ⚠️ `eyeT` 是**共享状态**：DOM 事件里更新、多处函数读取。模块只读，不拥有。
 * ============================================================ */
(function (global) {
  'use strict';

  function createLook(deps) {
    const D = deps || {};
    const getEye = D.getEye || (() => ({ x: 0, y: 0 }));
    const getLookTable = D.getLookTable || (() => []);
    const getDefaultLook = D.getDefaultLook || (() => []);
    const getGyroTable = D.getGyroTable || (() => []);
    const isViaPE = D.isViaPE || (() => false);

    /* 视线参数写入。
       优先走 paramExec（`__l2ParamExecPut(pid, v, 15)`），那是因为 paramExec 的三层档位
       （曲线/关系/玩家）需要参与裁决；否则直写 core 并**同步 `_savedParameters`**，
       否则帧末 loadParameters 会把它拉回去（同 §引脚 那类教训）。 */
    const _lookWrite = (core, pid, v) => {
      if (isViaPE() && typeof global.__l2ParamExecPut === 'function') {
        try { global.__l2ParamExecPut(pid, v, 15); return; } catch (e) {}
      }
      try { core.setParameterValueById(pid, v); } catch (e) {}
      try {
        const ix = core.getParameterIndex(pid);
        if (ix >= 0 && core._savedParameters && ix < core._savedParameters.length) {
          core._savedParameters[ix] = v;
          global.__l2LookSavedWrites = (global.__l2LookSavedWrites || 0) + 1;
        }
      } catch (e) {}
    };

    /* 按 look 表算当前目标值。
       `axis==='Y'` 取 `-eyeT.y`（屏幕 y 向下、参数 y 向上）。 */
    const _lookValsNow = () => {
      const out = Object.create(null);
      try {
        const eyeT = getEye();
        const tab = (global.__l2LookTableNow ? global.__l2LookTableNow() : getDefaultLook());
        for (let i = 0; i < tab.length; i++) {
          const it = tab[i]; if (!it || !it.param) continue;
          const raw = (it.axis === 'Y') ? -eyeT.y : eyeT.x;
          const f = (typeof it.factor === 'number' && it.factor > 0) ? it.factor : 1;
          const rg = (global.__l2LookRange ? global.__l2LookRange(it.param, f) : [-f, f]);
          let v = raw * f;
          if (v < rg[0]) v = rg[0]; else if (v > rg[1]) v = rg[1];
          out[it.param] = v;
        }
      } catch (e) {}
      return out;
    };

    /* 按 gyro 表算当前目标值：把 [-1,1] 的归一化输入映射到该参数的 range 区间。 */
    const _gyroValsNow = () => {
      const out = Object.create(null);
      try {
        const eyeT = getEye();
        const g = getGyroTable(); if (!g) return out;
        for (let i = 0; i < g.length; i++) {
          const it = g[i]; if (!it || !it.param) continue;
          const rg = (Array.isArray(it.range) && it.range.length === 2) ? it.range : [-1, 1];
          const ax = it.axis || 'XY';
          let n;
          if (ax === 'X') n = eyeT.x;
          else if (ax === 'Y') n = -eyeT.y;
          else n = (Math.abs(eyeT.x) > Math.abs(eyeT.y)) ? eyeT.x : (-eyeT.y);
          const mid = (rg[0] + rg[1]) / 2, half = (rg[1] - rg[0]) / 2;
          out[it.param] = mid + n * half;
        }
      } catch (e) {}
      return out;
    };

    return { _lookWrite, _lookValsNow, _gyroValsNow };
  }

  global.L2DLook = { createLook, _version: 1 };
})(typeof window !== 'undefined' ? window : globalThis);
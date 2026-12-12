/* ============================================================
 * l2d_hud.js — Live2D 参数读/写小工具（HUD 层）
 *
 * 拆分动机（2026-12-06，对照 SIREN `l2d/hud/*`）：
 *   原 `renderLive2D` 里的三个参数工具只依赖 coreModel：
 *     setParamSmooth    参数平滑到目标（带补间表 _smoothTw）
 *     _getParam         读参数现值（null 安全）
 *     _ensureSaveParamsHook  给 SaveParameters 挂钩子（幂等）
 *
 * ⚠️ **不含 `paramExec`**：它有 123 处引用，是整个参数系统的中枢
 *    （曲线档/关系档/玩家档三层裁决），拆分风险远高于收益，刻意留在原处。
 *
 * 依赖契约：
 *   getCore()  -> coreModel
 *   getParaRange() -> 可选，返回 {参数名: [min,max]}（游戏皮肤配置的 l2d_para_range）
 *                     缺省/返回空 ⇒ 退回 moc3 参数 min/max（旧行为）
 *   onTween()  -> 可选，补间表变更回调（诊断用）
 * ============================================================ */
(function (global) {
  'use strict';

  function createHudParams(deps) {
    const D = deps || {};
    const getCore = D.getCore || (() => null);
    const getParaRange = D.getParaRange || (() => null);

    /* 参数名 → {from,to,t0,dur} */
    const _smoothTw = Object.create(null);

    const setParamSmooth = (pid, to, ms) => {
      const core = getCore();
      const dur = (typeof ms === 'number' && ms > 0) ? ms / 1000 : 0.1;   /* 默认 100ms */
      let from = to;
      try { const i = core.getParameterIndex(pid); if (i >= 0) from = core.getParameterValueByIndex(i); } catch (e) {}
      if (Math.abs(from - to) < 1e-6) { try { core.setParameterValueById(pid, to); core.update(); } catch (e) {} return; }
      _smoothTw[pid] = { from, to, t0: performance.now(), dur };
    };

    const _getParam = (pname) => {
      if (!pname) return null;
      try {
        const core = getCore();
        const i = core.getParameterIndex(String(pname));
        if (i < 0) return null;
        return +core.getParameterValueByIndex(i);
      } catch (e) { return null; }
    };

    /* 补间表只读快照（等价原 `__l2SmoothDbg`） */
    const smoothDebug = () => {
      try {
        const o = [];
        for (const pid in _smoothTw) {
          const tw = _smoothTw[pid];
          const k = Math.min(1, (performance.now() - tw.t0) / 1000 / tw.dur);
          o.push({ pid, from: tw.from, to: tw.to, dur: tw.dur, k: +k.toFixed(4),
                   cur: (typeof tw._cur === 'number') ? tw._cur : null });
        }
        return o;
      } catch (e) { return []; }
    };

    const tweenRef = () => _smoothTw;

    /* 参数值域（带缓存）。取不到时退回 [-factor, factor]。
     ⚠️ 缓存在模块内：同一参数名只查一次 core。 */
    let _rangeCache = Object.create(null);
    const prange = (id, factor) => {
      if (_rangeCache[id]) return _rangeCache[id];
      let lo = -factor, hi = factor;
      /* 🔴 2026-12-12 V17-d：**优先用游戏皮肤配置的量程**（`l2d_para_range`）。
         ## 真源
         ```
         live2dpainting.lua:169-175  SetParaRange(name, range) ← 皮肤配置 l2d_para_range
                                     （前置 `type(x)=="table"`，字符串形态会被跳过）
         C# FixedReactRange @0x3B83D97  react 激活 ⇒ 参数钳进 [min,max]（字段 0xE0 paraRanges）
         ```
         ## 为什么 moc3 min/max 不够
         moc3 的 min/max 是**模型自身**的取值范围（如 ParamEyeBallX ±1），
         而游戏用皮肤配置把它**进一步收窄**（如 [-0.1, 0.1]）。
         实测（未接此层时）越界 22 处：bulaimodun_5 ParamAngleX 24.03 vs 游戏 [-20,20]、
         ParamEyeBallX 0.80 vs [-0.1,0.1]（8 倍）。
         ## 回退顺序
         ① 游戏量程命中 ⇒ 用它
         ② 否则 moc3 min/max（旧行为，94 个无关模型不受影响）
         ③ 否则 [-factor, factor]
         ⚠️ `_rangeCache` 必须随模型切换失效 —— `reset()` 已清，切皮肤处会调 reset。 */
      let usedGame = false;
      try {
        const tab = getParaRange();
        const rg = tab && tab[id];
        if (Array.isArray(rg) && rg.length === 2) {
          const g0 = Number(rg[0]), g1 = Number(rg[1]);
          if (isFinite(g0) && isFinite(g1) && g1 > g0) { lo = g0; hi = g1; usedGame = true; }
        }
      } catch (e) {}
      if (!usedGame) {
        try {
          const core = getCore();
          const a = core.getParameterMinimumValueById(id), b = core.getParameterMaximumValueById(id);
          if (typeof a === 'number' && typeof b === 'number' && isFinite(a) && isFinite(b) && b > a) { lo = a; hi = b; }
        } catch (e) {}
      }
      _rangeCache[id] = [lo, hi]; return _rangeCache[id];
    };

    const reset = () => {
      for (const k of Object.keys(_smoothTw)) delete _smoothTw[k];
      _rangeCache = Object.create(null);
    };

    return { setParamSmooth, _getParam, smoothDebug, tweenRef, prange, reset };
  }

  global.L2DHud = { createHudParams, _version: 1 };
})(typeof window !== 'undefined' ? window : globalThis);
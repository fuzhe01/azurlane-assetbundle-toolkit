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
 *   onTween()  -> 可选，补间表变更回调（诊断用）
 * ============================================================ */
(function (global) {
  'use strict';

  function createHudParams(deps) {
    const D = deps || {};
    const getCore = D.getCore || (() => null);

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
      /* 🔴 2026-12-13 回退（用户指出）：**这里必须用 moc3 参数自己的 min/max**，
         不能改用皮肤配置的 `l2d_para_range`。
         ## 为什么（index.html:9039-9041 的原始设计注释）
         ```
         落值方式：Factor 是**增益**不是绝对值，最终值 = 归一化坐标 × Factor，
         再按**该参数自己的 min/max** 夹紧（不同模型 ParamAngleX 值域不同，不能硬编码 ±30）。
         ```
         look 跟随的增益 30/10/1 取自源包 `CubismLookParameter`（每模型 6 条），
         夹紧范围是 **moc3 的 min/max** —— 这是**已验收过的正确幅度**（画廊「鼠标跟随」开关）。
         ## 我曾错误地改成 `l2d_para_range`
         结果 `ParamEyeBallX` 从 ±1 被压到 ±0.1（幅度缩小 10 倍）⇒ 用户立刻察觉幅度不对。
         而 `l2d_para_range` 的真源用途是 `FixedReactRange`（react 反应路径的钳制），
         与 look 跟随是**两个不同机制**，不能混用。
         ## 回退后
         `getParaRange` 依赖已**整个删除**（不留在代码里误导下一个会话）。 */
      try {
        const core = getCore();
        const a = core.getParameterMinimumValueById(id), b = core.getParameterMaximumValueById(id);
        if (typeof a === 'number' && typeof b === 'number' && isFinite(a) && isFinite(b) && b > a) { lo = a; hi = b; }
      } catch (e) {}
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
/* ============================================================
 * l2d_clickresp.js — 点击响应链
 *
 * 拆分动机（2026-12-07，对照 SIREN `dragmachine/type1.js` 的 focus/target 段
 * 与 `interaction/runtime.js` 的 react_pos 段）：
 *   原 `renderLive2D` 里的这一组是**一次点击的响应链**：
 *     _clickCdUntil     该区的点击冷却毫秒（真源 DRAG_CLICK_CD）
 *     _applyTargetFocus target_focus 生效（把 target 值写进参数）
 *     _tickDownTarget   down_target 到期回落（每帧）
 *     fireReactPos      react_pos 起补间（视线跟随的触发端）
 *     stepReactPos      react_pos 推进（每帧）
 *     clickDeferred     延迟点击（等 deferMs 后播）
 *
 * 依赖契约（全部 getter/setter，延迟求值）：
 *   getClickCd()  -> DRAG_CLICK_CD 表（只读）
 *   getDownTarget()-> DOWN_TARGET 表（**引用，模块会 delete 条目**）
 *   getReactTw()  -> _reactTw 表（**引用，模块会 delete 条目**）
 *   getReactHold()-> _reactHold 数值（只读）
 *   getCore()     -> coreModel
 *   getModelRef() -> window.__l2ModelRef（target_focus / tickDown 用）
 *   setTfDbg(v)   -> 写 window.__l2TfDbg（诊断）
 *   play(g)       -> play()（clickDeferred 用）
 *   getSel()      -> sel（写 value）
 *   reactRangeClamp(param, v) -> 皮肤 l2d_para_range 钳制（FixedReactRange 等价物，2026-12-16）
 * ============================================================ */
(function (global) {
  'use strict';

  function createClickResp(deps) {
    const D = deps || {};
    const getClickCd = D.getClickCd || (() => ({}));
    const getDownTarget = D.getDownTarget || (() => ({}));
    const getReactTw = D.getReactTw || (() => ({}));
    const getReactHold = D.getReactHold || (() => 0);
    const getCore = D.getCore || (() => null);
    const getModelRef = D.getModelRef || (() => null);
    const setTfDbg = D.setTfDbg || (() => {});
    const play = D.play || (() => false);
    const getSel = D.getSel || (() => null);
    const reactRangeClamp = D.reactRangeClamp || ((p, v) => v);

    /* 该区的点击冷却毫秒（缺省 0） */
    const _clickCdUntil = (drawName) => {
      const k = String(drawName || '').toLowerCase();
      const tv = getClickCd()[k];
      return (typeof tv === 'number') ? tv : 0;
    };

    /* target_focus 生效：把 target 值写进对应参数
       ⚠️ 参数名四级回退（导出规范把空 param 搬到 action 并置 param_was_action） */
    const _applyTargetFocus = (r) => {
      try {
        if (!r) return false;
        const at0 = r.at || r;
        const tf = (at0.target_focus === 1 || at0.target_focus === true);
        if (!tf) return false;
        const tv = (typeof at0.target === 'number') ? at0.target
                 : ((typeof r.target === 'number') ? r.target : null);
        const pn = at0.parameter || at0.param || r.param
                 || ((r.param_was_action || at0.param_was_action) ? (r.action || at0.action) : null)
                 || null;
        if (tv === null || !pn) return false;
        const m2 = getModelRef() || null;
        const cm = m2 && m2.internalModel && m2.internalModel.coreModel;
        if (!cm) return false;
        const ix = cm.getParameterIndex(String(pn));
        if (ix < 0) return false;
        cm.setParameterValueByIndex(ix, tv);
        try { setTfDbg({ draw: r.draw, pn: String(pn), wrote: tv, ok: true }); } catch (e) {}
        return true;
      } catch (e) { return false; }
    };

    /* down_target 到期回落（每帧） */
    const _tickDownTarget = () => {
      try {
        const now = performance.now();
        const DT = getDownTarget();
        for (const k in DT) {
          const d = DT[k];
          if (!d || now < d.revertAt) continue;
          const m2 = getModelRef() || null;
          const cm = m2 && m2.internalModel && m2.internalModel.coreModel;
          if (cm && d.ix >= 0 && d.ix < cm.getParameterCount()) {
            cm.setParameterValueByIndex(d.ix, d.start);
          }
          delete DT[k];
        }
      } catch (e) {}
    };

    /* react_pos 起补间（视线跟随的触发端） */
    const fireReactPos = (rows) => {
      try {
        const list = (rows || []).filter(r => r && r.param &&
          (typeof r.react_pos_x === 'number' || typeof r.react_pos_y === 'number'));
        if (!list.length) return false;
        const core = getCore();
        const TW = getReactTw();
        const now = performance.now();
        for (const r of list) {
          let to = null;
          if (typeof r.react_pos_x === 'number') to = r.react_pos_x;
          else if (typeof r.react_pos_y === 'number') to = r.react_pos_y;
          if (to === null || !isFinite(to)) continue;
          /* 🔴 2026-12-16：点击反应目标值按皮肤量程钳制（FixedReactRange）。
             未命中量程表的参数直通，保持原行为。 */
          to = reactRangeClamp(r.param, to);
          let from = to;
          try { const i = core.getParameterIndex(r.param); if (i >= 0) from = core.getParameterValueByIndex(i); } catch (e) {}
          const ms = (typeof r.smooth === 'number' && r.smooth > 0) ? r.smooth : 100;
          TW[r.param] = { from: from, to: to, back: from,
                          t0: now, dur: ms, hold: getReactHold() };
        }
        return Object.keys(TW).length > 0;
      } catch (e) { return false; }
    };

    /* react_pos 推进（每帧；缓入缓出 = 2k² / 1-(-2k+2)²/2） */
    const stepReactPos = (now) => {
      let active = false;
      const core = getCore();
      const TW = getReactTw();
      for (const p in TW) {
        const tw = TW[p];
        const el = now - tw.t0;
        const total = tw.dur + tw.hold + tw.dur;
        let v;
        if (el < tw.dur) {
          const k = el / tw.dur; v = tw.from + (tw.to - tw.from) * (k < .5 ? 2 * k * k : 1 - Math.pow(-2 * k + 2, 2) / 2);
        } else if (el < tw.dur + tw.hold) {
          v = tw.to;
        } else if (el < total) {
          const k = (el - tw.dur - tw.hold) / tw.dur;
          v = tw.to + (tw.back - tw.to) * (k < .5 ? 2 * k * k : 1 - Math.pow(-2 * k + 2, 2) / 2);
        } else { delete TW[p]; continue; }
        /* 🔴 2026-12-16：每帧写值再钳一次 —— tween 的 from（点击前实际值）可能本身越界，
           补间中途会越过 [min,max]；真源 FixedReactRange 每帧钳当前值，这里等价。 */
        try { core.setParameterValueById(p, reactRangeClamp(p, v)); } catch (e) {}
        active = true;
      }
      return active;
    };

    /* 延迟点击：等 deferMs 后播 */
    const clickDeferred = (actionName, areaName, deferMs) => {
      try {
        if (!deferMs || !actionName) { return false; }
        const nm = areaName; const act = actionName;
        setTimeout(() => {
          try {
            const r = play(act);
            if (r) {
              getSel().value = act;
              const pill = document.getElementById('l2Hit');
              if (pill) pill.textContent = '部位 ' + nm + ' → ' + act + '（延迟 ' + (deferMs / 1000) + 's）';
            }
          } catch (e) {}
        }, deferMs);
        return true;
      } catch (e) { return false; }
    };

    return { _clickCdUntil, _applyTargetFocus, _tickDownTarget,
             fireReactPos, stepReactPos, clickDeferred };
  }

  global.L2DClickResp = { createClickResp, _version: 1 };
})(typeof window !== 'undefined' ? window : globalThis);

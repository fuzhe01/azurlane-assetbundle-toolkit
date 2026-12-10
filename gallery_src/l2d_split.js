/* ============================================================
 * l2d_split.js — 分屏线（拖动型参数互动区）
 *
 * 拆分动机（2026-12-06，对照 SIREN `dragmachine/machinePointer.js` 的
 * "拖动参数 → 反解目标值" 一族）：
 *   原 `renderLive2D` 里的分屏线是一组内聚子系统：
 *     splitCfg / splitCalib / splitScreenX / splitMaskUsers / calibBoxOf /
 *     splitMaskOf / splitHitAt / splitMove
 *   共用 4 张缓存表，且要写 core 做两点标定。
 *
 * 依赖契约（全部通过 getter 注入，零全局读取）：
 *   getCore()          -> coreModel（会写参数 + update）
 *   getMdl()           -> PIXI Live2DModel（scale/x/y/internalModel）
 *   getWrap()          -> #l2wrap（getBoundingClientRect）
 *   getCm()            -> Cubism core（splitMove 写参数）
 *   getSkinKey()       -> 当前皮肤 key（缓存分键）
 *   getCostumeDrag()   -> COSTUME_DRAG[skinKey] 配置
 *   getParamDrawables()-> PARAM_DRAWABLES[skinKey]
 *   getPins()          -> costumePins() 目标表（splitMove 写）
 *   getPill()          -> #l2Hit 元素（提示文案）
 *   onLog(entry)       -> 写 window.__splitLog
 *
 * ⚠️ 这里不"顺手优化"任何判据：所有阈值、容差、兜底顺序与拆分前逐字一致。
 * ============================================================ */
(function (global) {
  'use strict';

  function createSplit(deps) {
    const D = deps || {};
    const getCore = D.getCore || (() => null);
    const getMdl = D.getMdl || (() => null);
    const getWrap = D.getWrap || (() => null);
    const getCm = D.getCm || (() => null);
    const getSkinKey = D.getSkinKey || (() => '');
    const getCostumeDrag = D.getCostumeDrag || (() => null);
    const getParamDrawables = D.getParamDrawables || (() => null);
    const getPins = D.getPins || (() => Object.create(null));
    const getPill = D.getPill || (() => null);
    const onLog = D.onLog || (() => {});

    const _splitCal = Object.create(null);
    const _splitMaskCache = Object.create(null);
    const _splitUserCache = Object.create(null);
    const _splitBoxCache = Object.create(null);

    const splitCfg = () => (getCostumeDrag() || []);

    const splitMaskUsers = (maskIdx) => {
      const ck = getSkinKey() + '|u|' + maskIdx;
      if (_splitUserCache[ck]) return _splitUserCache[ck];
      const out = [];
      try {
        const core = getCore(), m = core._model, n = core.getDrawableCount();
        for (let i = 0; i < n; i++) {
          const cnt = m.drawables.maskCounts[i], arr = m.drawables.masks[i];
          if (!arr) continue;
          for (let k = 0; k < cnt; k++) { if (arr[k] === maskIdx) { out.push(i); break; } }
        }
      } catch (e) {}
      _splitUserCache[ck] = out; return out;
    };

    const calibBoxOf = (idx, lo, hi) => {
      const ck = getSkinKey() + '|b|' + idx;
      if (_splitBoxCache[ck] !== undefined) return _splitBoxCache[ck];
      let box = null;
      try {
        const p = getCore().getDrawableVertexPositions(idx);
        if (p && p.length >= 4) {
          let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
          for (let k = 0; k + 1 < p.length; k += 2) {
            if (p[k] < x0) x0 = p[k]; if (p[k] > x1) x1 = p[k];
            if (p[k + 1] < y0) y0 = p[k + 1]; if (p[k + 1] > y1) y1 = p[k + 1];
          }
          box = { x0: x0, y0: y0, x1: x1, y1: y1 };
        }
      } catch (e) {}
      _splitBoxCache[ck] = box; return box;
    };

    const splitMaskOf = (pid) => {
      const ck = getSkinKey() + '|' + pid;
      if (_splitMaskCache[ck] !== undefined) return _splitMaskCache[ck];
      let best = -1;
      try {
        const core = getCore(), m = core._model, n = core.getDrawableCount();
        const map = getParamDrawables() || {};
        const drv = new Set(map[pid] || []);
        const fan = Object.create(null);
        for (let i = 0; i < n; i++) {
          const cnt = m.drawables.maskCounts[i], arr = m.drawables.masks[i];
          if (!arr) continue;
          for (let k = 0; k < cnt; k++) { const mi = arr[k]; fan[mi] = (fan[mi] || 0) + 1; }
        }
        let bestFan = 0;
        for (const key in fan) {
          const i = +key;
          if (!drv.has(i)) continue;
          if (fan[i] > bestFan) { bestFan = fan[i]; best = i; }
        }
        if (best < 0) {
          try {
            const _sv = (function () { try { return +core.getParameterValueById(pid); } catch (e) { return null; } })();
            const _grabV = (v) => {
              try {
                core.setParameterValueById(pid, v); core.update();
                const out = [];
                for (let i = 0; i < n; i++) { const p = core.getDrawableVertexPositions(i); out.push(p ? [p[0], p[1]] : null); }
                return out;
              } catch (e) { return null; }
            };
            let _lo = null, _hi = null;
            try { const ix = core.getParameterIndex(pid);
              if (ix >= 0) { _lo = core.getParameterMinimumValue(ix); _hi = core.getParameterMaximumValue(ix); } } catch (e) {}
            if (_lo === null || _hi === null || !(_hi > _lo)) { _lo = -1; _hi = 1; }
            const _A = _grabV(_lo), _B = _grabV(_hi);
            if (_sv !== null && isFinite(_sv)) try { core.setParameterValueById(pid, _sv); core.update(); } catch (e) {}
            if (_A && _B) {
              let _bestD = 0;
              for (const key in fan) {
                const i = +key;
                if (!_A[i] || !_B[i]) continue;
                const d = Math.max(Math.abs(_B[i][0] - _A[i][0]), Math.abs(_B[i][1] - _A[i][1]));
                if (d > 1e-4 && d > _bestD) { _bestD = d; best = i; }
              }
              if (best >= 0) try { global.__l2SplitMaskFix = (global.__l2SplitMaskFix || 0) + 1; } catch (e) {}
            }
          } catch (e) { try { global.__l2SplitMaskErr = String(e).slice(0, 120); } catch (e2) {} }
          if (best < 0) {
            for (const key in fan) {
              const i = +key;
              let vc = 0; try { vc = core.getDrawableVertexCount(i); } catch (e) {}
              if (vc === 4 && fan[i] > bestFan) { bestFan = fan[i]; best = i; }
            }
          }
        }
      } catch (e) { best = -1; }
      _splitMaskCache[ck] = best; return best;
    };

    const splitCalib = (item) => {
      let ppu = 1, cux = 1, cuy = 1;
      try { const _im = getMdl().internalModel; ppu = _im.pixelsPerUnit || 1;
            cux = _im.width / ppu; cuy = _im.height / ppu; } catch (e) {}
      const ck = getSkinKey() + '|' + item.id;
      if (_splitCal[ck]) return _splitCal[ck];
      const idx = splitMaskOf(item.id);
      if (idx < 0) { _splitCal[ck] = null; return null; }
      const core = getCore();
      const grab = (v) => {
        try {
          core.setParameterValueById(item.id, v);
          core.update();
          const p = core.getDrawableVertexPositions(idx);
          if (!p || p.length < 8) return null;
          const out = []; for (let k = 0; k + 1 < p.length; k += 2) out.push([p[k], p[k + 1]]);
          return out;
        } catch (e) { return null; }
      };
      let saved = null; try { saved = +core.getParameterValueById(item.id); } catch (e) {}
      let lo = item.lo, hi = item.hi;
      try { const ix = core.getParameterIndex(item.id);
        if (ix >= 0) { lo = core.getParameterMinimumValue(ix); hi = core.getParameterMaximumValue(ix); } } catch (e) {}
      const A = grab(lo), B = grab(hi);
      if (saved !== null && isFinite(saved)) try { core.setParameterValueById(item.id, saved); core.update(); } catch (e) {}
      if (!A || !B || A.length !== B.length) { _splitCal[ck] = null; return null; }
      const _pickEdge = (V) => {
        const _ord = V.map((pt, i) => [pt[0], i]).sort((a, b) => a[0] - b[0]);
        const _left = _ord.slice(0, 2).map(o => o[1]).map(i => ({ x: V[i][0], y: V[i][1] }));
        const _right = _ord.slice(-2).map(o => o[1]).map(i => ({ x: V[i][0], y: V[i][1] }));
        const _avg = (arr) => arr.reduce((s, p) => s + p.x, 0) / arr.length;
        return { left: _left, right: _right, leftAvg: _avg(_left), rightAvg: _avg(_right) };
      };
      const _ea = _pickEdge(A), _eb = _pickEdge(B);
      const _distLeft = Math.abs(_ea.leftAvg) + Math.abs(_eb.leftAvg);
      const _distRight = Math.abs(_ea.rightAvg) + Math.abs(_eb.rightAvg);
      const _useRight = _distRight < _distLeft;
      const ca = _useRight ? _ea.right : _ea.left;
      const cb = _useRight ? _eb.right : _eb.left;
      try { global.__l2SplitEdge = (global.__l2SplitEdge || 0) + 1;
        global.__l2SplitEdgeLast = { useRight: _useRight, distLeft: +_distLeft.toFixed(1),
          distRight: +_distRight.toFixed(1), caX: [+ca[0].x.toFixed(1), +ca[1].x.toFixed(1)],
          cbX: [+cb[0].x.toFixed(1), +cb[1].x.toFixed(1)] }; } catch (e) {}
      const edgeXs = [ca[0].x, ca[1].x, cb[0].x, cb[1].x];
      const eMin = Math.min.apply(null, edgeXs), eMax = Math.max.apply(null, edgeXs);
      let vMin = lo, vMax = hi;
      if (eMax - eMin > 1e-6) {
        const mg = (item.margin === undefined ? 0.03 : item.margin) * cux;
        const canvasLo = -cux / 2 + mg, canvasHi = cux / 2 - mg;
        const vAt = (x) => lo + (x - eMin) / (eMax - eMin) * (hi - lo);
        const v1 = vAt(canvasLo), v2 = vAt(canvasHi);
        vMin = Math.max(lo, Math.min(v1, v2));
        vMax = Math.min(hi, Math.max(v1, v2));
      }
      if (!(vMax - vMin > 1e-6)) { const m = (hi - lo) * 0.08; vMin = lo + m; vMax = hi - m; }
      const cal = { lo, hi, A, B, la: ca, lb: cb, idx, vMin, vMax,
                    edgeV: [+eMin.toFixed(2), +eMax.toFixed(2)],
                    canvasV: [+(-cux / 2).toFixed(2), +(cux / 2).toFixed(2)] };
      _splitCal[ck] = cal; return cal;
    };

    const splitScreenX = (item, val, clientY) => {
      try {
        let ppu = 1, cux = 1, cuy = 1, _imW = 8000, _imH = 4610;
      try { const _im = getMdl().internalModel; ppu = _im.pixelsPerUnit || 1;
            cux = _im.width / ppu; cuy = _im.height / ppu;
            _imW = _im.width || 8000; _imH = _im.height || 4610; } catch (e) {}
        const cal = splitCalib(item); if (!cal) return null;
        const t = (cal.hi - cal.lo) < 1e-9 ? 0 : Math.max(0, Math.min(1, (val - cal.lo) / (cal.hi - cal.lo)));
        const r = getWrap().getBoundingClientRect();
        const mdl = getMdl(), s = mdl.scale.x;
        /* 🔴 2026-12-10 P2 修：顶点是**模型本地像素**，不是 V 单位
           ## 实测（ougen_8）
           ```
           ppu=280  imW=8000  imH=4610  mdl.x=-290.93  s=0.21286  画布 w=1570
           顶点 x≈25.34（像素）
           旧式 (vx + cux/2)*ppu*s = 2367.17  ← 远超画布右边界 1570
           新式 (vx + imW/2)*s     =  862.30  ← 画布内
           差 1504.87 px ⇒ band=26 在画布内永远命中不了 ⇒ 拖不动
           ```
           ## 为什么不再乘 ppu
           ```
           PIXI 的 mdl.scale 已把 ppu 折进去（scale.x = factor/ppu）
           屏幕 x = mdl.x + (顶点 + CanvasOriginX) * mdl.scale.x
           ``` */
        const V2S = (vx) => r.left + mdl.x + (vx + _imW / 2) * s;
        const Y2V = (cy) => _imH / 2 - ((cy - r.top) - mdl.y) / s;
        const Vy = Y2V(clientY);
        const edgeXAt = (pts) => {
          const [p0,p1] = pts;
          const dy = p1.y - p0.y;
          const k = (Math.abs(dy) < 1e-6) ? 0 : ((Vy - p0.y) / dy);
          return p0.x + (p1.x - p0.x) * Math.max(0, Math.min(1, k));
        };
        const xa = edgeXAt(cal.la), xb = edgeXAt(cal.lb);
        return V2S(xa + (xb - xa) * t);
      } catch (e) { return null; }
    };

    const splitHitAt = (cx, cy) => {
      for (const it of splitCfg()) {
        let cur = null;
        try { cur = +getCore().getParameterValueById(it.id); } catch (e) { cur = null; }
        if (cur === null || !isFinite(cur)) continue;
        const sx = splitScreenX(it, cur, cy);
        if (sx === null) continue;
        if (Math.abs(cx - sx) <= it.band) return { it: it, sx: sx, x0: cx, v0: cur };
      }
      return null;
    };

    const splitMove = (st, cx, cy) => {
      let ppu = 1, cux = 1, cuy = 1, _imW = 8000, _imH = 4610;
      try { const _im = getMdl().internalModel; ppu = _im.pixelsPerUnit || 1;
            cux = _im.width / ppu; cuy = _im.height / ppu;
            _imW = _im.width || 8000; _imH = _im.height || 4610; } catch (e) {}
      const it = st.it;
      const cal = splitCalib(it);
      if (!cal) return null;
      const r = getWrap().getBoundingClientRect();
      const mdl = getMdl(), s = mdl.scale.x;
      /* 🔴 2026-12-10 P2 修：与 splitScreenX 统一口径
         顶点是模型本地像素；PIXI 的 mdl.scale 已含 ppu ⇒ 不再乘 ppu
         实测 ougen_8：旧式给 2367.17（画布仅 1570 宽）⇒ 线在画布外 ⇒ 拖不动 */
      const V2S = (vx) => r.left + mdl.x + (vx + _imW / 2) * s;
      const Vy = _imH / 2 - ((cy - r.top) - mdl.y) / s;
      const edgeXAt = (pts) => {
        const [p0,p1] = pts;
        const dy = p1.y - p0.y;
        const k = (Math.abs(dy) < 1e-6) ? 0 : ((Vy - p0.y) / dy);
        return p0.x + (p1.x - p0.x) * Math.max(0, Math.min(1, k));
      };
      const xa = V2S(edgeXAt(cal.la)), xb = V2S(edgeXAt(cal.lb));
      if (Math.abs(xb - xa) < 1e-6) return null;
      let t = (cx - xa) / (xb - xa);
      t = Math.max(0, Math.min(1, t));
      let v = cal.lo + t * (cal.hi - cal.lo);
      if (cal.vMin !== undefined && cal.vMax !== undefined) {
        v = Math.max(cal.vMin, Math.min(cal.vMax, v));
      }
      const pins = getPins();
      pins[it.id] = v;
      try { getCm().setParameterValueById(it.id, v); } catch (e) {}
      const pill = getPill();
      if (pill) pill.textContent = (it.label || it.id) + ' · ' + it.id + ' → ' + v.toFixed(2);
      try{ global.__splitLog=(global.__splitLog||[]).concat([[it.id,v,Date.now()]]); }catch(e){}
      return v;
    };

    const reset = () => {
      for (const k of Object.keys(_splitCal)) delete _splitCal[k];
      for (const k of Object.keys(_splitMaskCache)) delete _splitMaskCache[k];
      for (const k of Object.keys(_splitUserCache)) delete _splitUserCache[k];
      for (const k of Object.keys(_splitBoxCache)) delete _splitBoxCache[k];
    };

    return { splitCfg, splitCalib, splitScreenX, splitMaskUsers, calibBoxOf,
             splitMaskOf, splitHitAt, splitMove, reset };
  }

  global.L2DSplit = { createSplit, _version: 1 };
})(typeof window !== 'undefined' ? window : globalThis);

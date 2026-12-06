/* ============================================================
 * l2d_hittest.js — Live2D 命中判定模块
 *
 * 拆分动机（2026-12-06，对照 SIREN `src/interaction/hitTest.js`）：
 *   原 `renderLive2D` 是 16070 行的单函数，命中判定这组逻辑内聚、
 *   对外依赖少，SIREN 把它们独立成 hitTest.js。
 *
 * 分批：
 *   第一批（已上线）：triIn / triArea —— 零依赖纯函数
 *   第二批（本版）：geomOf / visOf / hitAll / dpIndexOf / hitAt
 *     —— 通过 createHitTester(deps) 工厂注入依赖，闭包状态
 *        （_visLatch/_visLast/_dpCache*）随之迁入工厂实例。
 *
 * 设计原则：
 *   1. **零全局读取**：所有外部数据用 getter 注入，模块内不碰 window/core 全局。
 *   2. 纯函数优先：triIn/triArea 无状态可单测。
 *   3. 行为逐字等价：所有判据/阈值/注释结论与原实现一致，不做任何"顺手优化"。
 *
 * ⚠️ core 与 hitAreas **每次换模型都会重建**，所以 deps 必须用 getter
 *    （`getCore: ()=>core`）而不是传值 —— 传值会在换模型后指向已销毁的旧对象。
 * ============================================================ */
(function (global) {
  'use strict';

  /* ---------- 纯几何 ---------- */

  /* 点在三角形内（重心坐标，含边界容差）。pad 默认 0.02 吸收事件派发间隙的位移。 */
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

  /* ---------- 有状态命中测试器（工厂） ---------- */

  /**
   * deps:
   *   getCore()      -> Cubism coreModel（当前模型）
   *   getHitAreas()  -> [{name, idx, id}, ...]
   *   getSkinKey()   -> 当前皮肤 key（字符串）
   *   getRows()      -> 该皮肤的 ship_l2d 行数组（可能异步未到 ⇒ 返回 []）
   *   getSplitHit()  -> (x,y) => {it:{id}} | null   分屏线兜底
   */
  function createHitTester(deps) {
    const getCore = deps.getCore;
    const getHitAreas = deps.getHitAreas;
    const getSkinKey = deps.getSkinKey || (() => '');
    /* 行数据分两级注入（保持与旧实现逐字同构，便于静态等价校验）：
       getRowsCache  = KEY2ROWS_CACHE[sk.key]（同步表，可能尚未 fetch 完）
       getRowsFallback = window.__l2Rows()（兜底出口） */
    const getRowsCache = deps.getRowsCache || (() => null);
    const getRowsFallback = deps.getRowsFallback || (() => null);
    const getSplitHit = deps.getSplitHit || (() => null);

    /* visOf 的锁存状态（复刻 SDK MeshRenderer.enabled 语义） */
    let _visLatch = Object.create(null);
    let _visLast = Object.create(null);
    /* dpIndexOf 的缓存（按 sk.key + 行数校验） */
    let _dpCache = null, _dpCacheKey = null, _dpCacheRows = 0;

    /* ── 纯几何：单区几何（顶点 + 包围盒 + 四边形面积）──
       分工铁律（勿混）：
         geomOf = 纯几何（可缓存）；hitAll = 几何 + 当帧 vis 筛选（不可缓存）；
         优先级 = 真源「dragParts 下标最大者胜」（GetDragPart 的 cmovg）。 */
    const geomOf = (ha) => {
      const core = getCore();
      const p = core.getDrawableVertexPositions(ha.idx);
      if (!p || !p.length) return null;
      let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
      for (let k = 0; k + 1 < p.length; k += 2) {
        if (p[k] < x0) x0 = p[k]; if (p[k] > x1) x1 = p[k];
        if (p[k + 1] < y0) y0 = p[k + 1]; if (p[k + 1] > y1) y1 = p[k + 1];
      }
      const g = { x0, y0, x1, y1, quad: null };
      if (p.length === 8) {
        const v = [[p[0], p[1]], [p[2], p[3]], [p[4], p[5]], [p[6], p[7]]];
        g.quad = { v, area: triArea(v[0], v[1], v[2]) + triArea(v[1], v[3], v[2]) };
      }
      /* 退化框必须挡掉：面积 0 或极窄的 Touch* 在「最小面积优先」下会抢走合法大框点击。
         ⚠️ Cubism 隐藏件的退化尺寸是 0.5×0.5（面积 0.25 逃过 1e-6），由 vis 判据拦。 */
      const a = g.quad ? g.quad.area : (g.x1 - g.x0) * (g.y1 - g.y0);
      if (a < 1e-6 || Math.min(g.x1 - g.x0, g.y1 - g.y0) < 1e-4) return null;
      /* ⚠️ 禁止在此加「画布求交」判据：§51 已实验推翻（出画的区是换装按钮停放位，
         动画一开随部件进画面）。要改先读 TROUBLESHOOTING §51。 */
      return g;
    };

    /* ── 可见性锁存（复刻官方 SDK MeshRenderer.enabled）──
       true→false 锁 false；false→true 锁 true；vis 未变不改（等价 IsVisibilityDirty=false）。
       读不到 vis 时不改锁存值，首次见到按 true。 */
    const visOf = (idx) => {
      try {
        const core = getCore();
        if (!core.getDrawableDynamicFlagIsVisible) return true;
        const cur = !!core.getDrawableDynamicFlagIsVisible(idx);
        const k = String(idx);
        if (!(k in _visLatch)) {
          _visLatch[k] = true; _visLast[k] = cur;
          return true;
        }
        if (_visLast[k] !== cur) { _visLatch[k] = cur; _visLast[k] = cur; }
        return _visLatch[k];
      } catch (e) { return true; }
    };

    /* ── 含点候选：几何包住该点的可用框 ──
       ⚠️ 不判 vis（S1146 铁证：游戏的 OnDynamicDrawableData 从不调
       OnDrawableVisiblityDidChange ⇒ MeshRenderer.enabled 恒 true ⇒ 判定区恒可点）。 */
    const hitAll = (mx, my) => {
      const out = [];
      for (const ha of getHitAreas()) {
        const g = geomOf(ha); if (!g) continue;
        /* 包围盒预筛，容差 2%：只吸收派发事件间隙的呼吸/物理位移 */
        const hw = Math.max(1e-6, (g.x1 - g.x0) / 2), hh = Math.max(1e-6, (g.y1 - g.y0) / 2);
        if (mx < g.x0 - hw * 0.02 || mx > g.x1 + hw * 0.02 ||
            my < g.y0 - hh * 0.02 || my > g.y1 + hh * 0.02) continue;
        if (g.quad) {
          const v = g.quad.v;
          if (!triIn(mx, my, v[0], v[1], v[2]) && !triIn(mx, my, v[1], v[3], v[2])) continue;
          out.push({ name: ha.name, area: g.quad.area, idx: ha.idx, vis: visOf(ha.idx) });
        } else {
          out.push({ name: ha.name, area: (g.x1 - g.x0) * (g.y1 - g.y0), idx: ha.idx,
                     vis: visOf(ha.idx) });
        }
      }
      return out;
    };

    /* ── dragParts 下标表（真源 dragParts 顺序，1-based）──
       缓存必须只在**数据已到**时才成立：空数据不缓存，否则首次点击早于
       fetch 完成会把「只有 3 个标准区」永久缓存住（本项目踩过）。 */
    const dpIndexOf = () => {
      try {
        if (_dpCache && _dpCacheKey === getSkinKey() && _dpCacheRows > 0) return _dpCache;
        const idx = {};
        idx['touchspecial'] = 1; idx['touchhead'] = 2; idx['touchbody'] = 3;  /* 真源顺序 1-based */
        let _rows = [];
        try { _rows = (getRowsCache()) || []; } catch (e) { _rows = []; }
        if (!_rows.length) { try { _rows = (getRowsFallback()) || []; } catch (e) { _rows = []; } }
        let n = 4;
        for (const r of _rows) {
          const d = r && r.draw;
          if (!d) continue;
          const k = String(d).toLowerCase();
          if (k in idx) continue;
          idx[k] = n++;
        }
        if (_rows.length) { _dpCache = idx; _dpCacheKey = getSkinKey(); _dpCacheRows = _rows.length; }
        try { global.__l2DragParts = Object.keys(idx); global.__l2DpRows = _rows.length; } catch (e) {}
        return idx;
      } catch (e) { try { global.__l2StrictDPErr = String(e); } catch (e2) {} return {}; }
    };

    /* ── 单点裁决 ──
       几何落空时走分屏线兜底（只在几何完全落空时才兜）；有任何候选则按
       「dragParts 下标最大者胜」（真源 GetDragPart），未注册的区不参与竞选。 */
    const hitAt = (mx, my) => {
      const cands = hitAll(mx, my);
      if (!cands.length) {
        try {
          const sp = getSplitHit(mx, my);
          if (sp && sp.it && sp.it.id) {
            const rows = (getRowsCache() && getRowsCache()) || [];
            const pid = String(sp.it.id);
            for (const o of rows) {
              if (String(o && o.param || '') === pid && o.draw) return String(o.draw);
            }
          }
        } catch (e) {}
        return null;
      }
      if (!cands.length) return null;   /* 原实现的冗余死代码，保留以维持逐字等价 */
      const _dp = dpIndexOf();
      let bestP = -1, best = null;
      for (const c of cands) {
        const p = _dp[String(c.name).toLowerCase()];
        if (p === undefined) continue;      /* 未注册 ⇒ 不参与 */
        if (p > bestP) { bestP = p; best = c; }
      }
      return best ? best.name : null;
    };

    /* 换模型时清锁存/缓存（由页面在 renderLive2D 入口调用） */
    const reset = () => {
      _visLatch = Object.create(null);
      _visLast = Object.create(null);
      _dpCache = null; _dpCacheKey = null; _dpCacheRows = 0;
    };

    return { geomOf, visOf, hitAll, dpIndexOf, hitAt, reset };
  }

  global.L2DHit = { triIn, triArea, createHitTester, _version: 2 };
})(typeof window !== 'undefined' ? window : globalThis);

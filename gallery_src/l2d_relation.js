/* ============================================================
 * l2d_relation.js — relation 拖拽状态机
 *
 * 拆分动机（2026-12-06，对照 SIREN `dragmachine/machineRelation.js` +
 * `l2d/motion/fixParameterTargetValue`）：
 *   原 `renderLive2D` 里这套 relation 状态机由 9 个成员组成，
 *   全部围绕**一张以行对象为键的 WeakMap** 运转：
 *     _relStates(WeakMap) / _relStateOf / _relSV / _relFix / _relRawTarget /
 *     relStart / relMove / relRelease / _relRowsOf
 *
 * ⚠️ 为什么状态必须用 WeakMap：同一 `draw` 可能有多行、`param` 可能都为空
 *    （实测 `wuzang_3/TouchDrag2` 就是两行、指向两组不同参数），
 *    用字符串键会互相覆盖。
 *
 * ⚠️ **外部 3 处直接 `_relStates.get(r)`**（stateApply 与诊断出口），
 *    所以模块必须把 WeakMap **引用**暴露出去，页面侧保留同名绑定，
 *    既有访问点零改动。
 *
 * 依赖契约：
 *   getSkinKey() -> 皮肤 key（行缓存分键）
 *   getRows()    -> KEY2ROWS_CACHE[skinKey]（用于 _relRowsOf）
 *
 * ⚠️ `_relLastT` 与 `relDown` **不在本模块**：它们被外部多处直接写
 *    （stateApply 每帧写 `_relLastT=_now`、onDown/onUp 管 relDown），
 *    迁进来就要双向 setter，收益为负。
 * ============================================================ */
(function (global) {
  'use strict';

  function createRelation(deps) {
    const D = deps || {};
    const getSkinKey = D.getSkinKey || (() => '');
    const getRows = D.getRows || (() => []);

    /* 运行时状态以**行对象**为键 */
    const _relStates = new WeakMap();
    let _relRowsCache = null;               /* {key, rows} —— 切模型即失效 */

    const _relRowsOf = () => {
      try {
        if (_relRowsCache && _relRowsCache.key === getSkinKey()) return _relRowsCache.rows;
        const rows = ((getRows()) || []).filter(r => r && r.relation);
        _relRowsCache = { key: getSkinKey(), rows };
        return rows;
      } catch (e) { return []; }
    };

    /* 真源 `fixParameterTargetValue`（live2ddrag.lua:907-925）逐字等价。
       ⚠️ 三层：方向门控 → abs → config range 钳制。到此为止。
       **不做 moc3 量程钳制**——真源允许越界（越界值由内核关键形态求值映射）。 */
    const _relFix = (v, r) => {
      try {
        if (typeof v !== 'number' || !isFinite(v)) return 0;
        const dd = (typeof r.drag_direct === 'number') ? r.drag_direct : 0;
        if (v < 0 && dd === 1) v = 0;                  /* 仅正向 */
        else if (v > 0 && dd === 2) v = 0;             /* 仅负向 */
        if (r.range_abs === 1) v = Math.abs(v);
        const rg = (r.range && r.range.length === 2) ? r.range : [0, 0];   /* 缺省 range = {0,0} */
        if (v < rg[0]) v = rg[0]; else if (rg[1] < v) v = rg[1];
        return v;
      } catch (e) { return 0; }
    };

    const _relSV = (r) => ((typeof r.start_value === 'number') ? r.start_value : 0);

    /* 该行某轴的「原始目标」（真源 :848-852 的 slot10）：
       `offset_x` 为 0/缺 ⇒ 真源 `offsetX=nil` ⇒ `offsetDragX` 永不更新 ⇒ 恒 startValue。 */
    const _relRawTarget = (st, r, axis) => {
      const sv = _relSV(r);
      if (axis === 'x') return (typeof r.offset_x === 'number' && r.offset_x !== 0) ? st.offX : sv;
      return (typeof r.offset_y === 'number' && r.offset_y !== 0) ? st.offY : sv;
    };

    const _relStateOf = (r) => {
      let st = _relStates.get(r);
      if (st) return st;
      const sv = _relSV(r);
      st = { offX: sv, tgtX: sv, offY: sv, tgtY: sv, downX: 0, downY: 0, curX: 0, curY: 0,
             active: false, revAt: null, vx: sv, vy: sv };
      _relStates.set(r, st);
      return st;
    };

    /* 按下：真源 `startDrag` —— 同名 draw 的**每一行**各自 startDrag */
    const relStart = (rows, cx, cy) => {
      for (const r of rows) {
        const st = _relStateOf(r);
        if (st.active) continue;                 /* 真源 `if not _active` 才重置 */
        st.active = true; st.downX = cx; st.downY = cy; st.curX = cx; st.curY = cy;
        st.revAt = null;                          /* 拖动中作废未到期的回弹 */
      }
    };

    /* 移动：真源 `updateDrag` —— 两轴独立，灵敏度各取该行自己的 offset_x/offset_y */
    const relMove = (rows, cx, cy) => {
      for (const r of rows) {
        const st = _relStates.get(r); if (!st || !st.active) continue;
        st.curX = cx; st.curY = cy;
        const ox = r.offset_x, oy = r.offset_y;
        if (typeof ox === 'number' && ox !== 0) st.offX = st.tgtX + (cx - st.downX) / ox;
        if (typeof oy === 'number' && oy !== 0) st.offY = st.tgtY + (cy - st.downY) / oy;
      }
    };

    /* 松手：真源 `stopDrag`（`tgt = fix(off)`）+ `setParameterRevert`
       （`revert>0` ⇒ 延迟 `revert` ms 后回 `start_value`；`revert=-1` ⇒ 保持）。 */
    const relRelease = (rows) => {
      const t = performance.now();
      for (const r of rows) {
        const st = _relStates.get(r); if (!st || !st.active) continue;
        st.offX = _relFix(st.offX, r);
        st.offY = _relFix(st.offY, r);
        st.tgtX = st.offX; st.tgtY = st.offY;
        st.active = false;
        const rv = (typeof r.revert === 'number') ? r.revert : -1;
        st.revAt = (rv > 0) ? (t + rv) : null;
      }
    };

    const reset = () => { _relRowsCache = null; };

    return { _relStates, _relStateOf, _relSV, _relFix, _relRawTarget,
             relStart, relMove, relRelease, _relRowsOf, reset,
             statesRef: () => _relStates };
  }

  global.L2DRelation = { createRelation, _version: 1 };
})(typeof window !== 'undefined' ? window : globalThis);
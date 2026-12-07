/* ============================================================
 * l2d_typejudge.js — 点击类型判定（type=1 / type=3 的资格判定）
 *
 * 拆分动机（2026-12-07，对照 SIREN `dragmachine/type1.js` + `type3.js`）：
 *   原 `renderLive2D` 里的这四个是**点击类型分派**的判定层：
 *     _rowUsable     行是否可用（有 action / 有 down+target）
 *     _type3RowsOf   找某区的 type=3 行（含 action_list）
 *     _type3DownEnd  重置按住状态（写 _t3Hold）
 *     _type1Judge    type=1 判定（参数接近 + 按住时长，真源 live2ddrag.lua:1029-1037）
 *
 * 依赖契约：
 *   getRows()   -> KEY2ROWS_CACHE[skinKey]（type3 行查询）
 *   setT3Hold(v)-> 写页面 `_t3Hold`（type3 按住状态，被 _type3DownStart/_type3HoldTick 读写）
 *
 * ⚠️ `_type1Judge` 的返回值里含 `'EXC '+String(e)` —— 那是**字符串字面量**，
 *    不是外部变量 `EXC`（早期静态分析误判过一次）。
 * ============================================================ */
(function (global) {
  'use strict';

  function createTypeJudge(deps) {
    const D = deps || {};
    const getRows = D.getRows || (() => null);
    /* _type3RowsOf 需要「行数组或 null」语义（旧版写 \...||null\） */
    const getRowsOrNull = D.getRowsOrNull || (() => null);
    const setT3Hold = D.setT3Hold || (() => {});

    /* 行是否可用：有 action，或有 down+target（at 里或行上） */
    const _rowUsable = (r) => {
      try {
        if (!r) return false;
        if (r.action) return true;
        const at0 = r.at || {};
        if (at0.down && typeof at0.target === 'number') return true;
        if (r.down && typeof r.target === 'number') return true;
        return false;
      } catch (e) { return false; }
    };

    /* 找某区的 type=3 行（含 action_list） */
    const _type3RowsOf = (drawName) => {
      try {
        const rows0 = getRowsOrNull();
        if (!rows0) return null;
        const k = String(drawName || '').toLowerCase();
        for (const r of rows0) {
          if (!r) continue;
          if (String(r.draw || '').toLowerCase() !== k) continue;
          const at = r.at || {};
          if (at.type !== 3) continue;
          if (!Array.isArray(r.action_list) || !r.action_list.length) continue;
          return { row: r, at: at, list: r.action_list };
        }
        return null;
      } catch (e) { return null; }
    };

    /* 重置按住状态 */
    const _type3DownEnd = () => { setT3Hold(null); };

    /* type=1 判定：参数接近（容差 25%）+ 按住时长足够
       真源 live2ddrag.lua:1029-1037（区间是 num 数组，不是 range） */
    const _type1Judge = (am2, heldMs, getParam) => {
      try {
        const pn = am2.param || am2.parameter || null;
        const want = (typeof am2.num === 'number') ? am2.num : null;
        const _gp = (typeof getParam === 'function') ? getParam : null;
        const cur = _gp ? _gp(pn) : null;
        if (cur === null || want === null) {
          return { ok: false, why: '缺参数或 num', pn: pn, cur: cur, want: want };
        }
        const tol = Math.abs(want) * 0.25;
        if (Math.abs(cur - want) >= tol) {
          return { ok: false, why: '参数偏离超过容差', pn: pn, cur: cur, want: want, tol: tol };
        }
        const needMs = (typeof am2.time === 'number') ? am2.time * 1000 : 0;
        const held = Number(heldMs) || 0;
        if (held < needMs) {
          return { ok: false, why: '按住时长不足', pn: pn, cur: cur, want: want,
                   tol: tol, heldMs: held, needMs: needMs };
        }
        return { ok: true, why: '参数到位且按住时长足够', pn: pn, cur: cur, want: want,
                 tol: tol, heldMs: held, needMs: needMs };
      } catch (e) { return { ok: false, why: 'EXC ' + String(e).slice(0, 80) }; }
    };

    return { _rowUsable, _type3RowsOf, _type3DownEnd, _type1Judge };
  }

  global.L2DTypeJudge = { createTypeJudge, _version: 1 };
})(typeof window !== 'undefined' ? window : globalThis);
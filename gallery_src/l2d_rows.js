/* ============================================================
 * l2d_rows.js — Live2D 配置行查询（只读过滤）
 *
 * 拆分动机（2026-12-06）：全量扫描后挑出「只读 KEY2ROWS_CACHE、无副作用」
 * 的一族查询函数——它们是同一模式的纯过滤，最适合合并成模块。
 *
 * 依赖契约（唯一）：
 *   getRows() -> 当前皮肤的 ship_l2d 行数组（KEY2ROWS_CACHE[skinKey] || []）
 *
 * ⚠️ 本模块**只读**，不写任何表、不发事件、不碰 core。
 * ============================================================ */
(function (global) {
  'use strict';

  function createRowQueries(deps) {
    const getRows = (deps && deps.getRows) || (() => []);
    /* relRowsForDraw 走另一张缓存（_relRowsOf 里已按 relation.xy 预过滤） */
    const getRelRowsOf = (deps && deps.getRelRowsOf) || (() => []);

    /* parts_data 拖动型互动区（parts.length>1 且 param 非空） */
    const _partStepRows = (drawName) => {
      try {
        const rows = (getRows()) || [];
        const key = String(drawName || '').toLowerCase();
        if (!key) return [];
        return rows.filter(r => String(r.draw || '').toLowerCase() === key
                 && r.parts_data && Array.isArray(r.parts_data.parts)
                 && r.parts_data.parts.length > 1 && r.param && r.param !== 'empty');
      } catch (e) { return []; }
    };

    /* relation.delayed 分组（延迟联动的目标组） */
    const _delayedGroups = () => {
      try {
        const rows = (getRows()) || [];
        const gs = [];
        for (const r of rows) {
          const rel = (r && r.relation) || null;
          if (!rel || !Array.isArray(rel.delayed) || !rel.delayed.length) continue;
          const items = rel.delayed.filter(it => it && it.name);
          if (!items.length) continue;
          gs.push({ srcAction: r.action || null, items,
                    active: false, t0: null });
        }
        return gs;
      } catch (e) { return []; }
    };

    /* react_pos 行（视线跟随的候选参数）。
       真源判据：0 视为「该轴未设置」（live2ddrag.lua:53-54 的构造）。 */
    const _reactPosRows = () => {
      try {
        const out = [];
        const rows = (getRows()) || [];
        for (const r of rows) {
          if (!r || !r.param) continue;
          const x = (typeof r.react_pos_x === 'number') ? r.react_pos_x : null;
          const y = (typeof r.react_pos_y === 'number') ? r.react_pos_y : null;
          if ((x === null || x === 0) && (y === null || y === 0)) continue;
          out.push({ param: String(r.param), x: (x === 0 ? null : x), y: (y === 0 ? null : y) });
        }
        return out;
      } catch (e) { return []; }
    };

    /* 某 drawable 名下带 relation.xy 的行（共用 _relRowsOf 缓存） */
    const relRowsForDraw = (drawName) => {
      try {
        const k = String(drawName || '').toLowerCase();
        if (!k) return [];
        return getRelRowsOf().filter(r => String(r.draw || '').toLowerCase() === k
          && r.relation && r.relation.xy);
      } catch (e) { return []; }
    };

    /* 某动作组名 → 驱动它的区名列表。
       同一动作组可能被多个区驱动（实测 48 组有此情况）。
       兜底：`touch_dragN` 匹配不到时按命名约定反推 `TouchDragN`。 */
    const _drawsOfGroup = (g) => {
      try {
        const want = String(g || '');
        if (!want) return [];
        const out = [];
        const rows = (getRows()) || [];
        for (const r of rows) {
          if (!r) continue;
          const a = r.action;
          const hit = Array.isArray(a) ? a.includes(want) : (String(a || '') === want);
          if (hit && r.draw) out.push(String(r.draw));
        }
        if (!out.length) {
          const mm2 = want.match(/^(?:touch_)?drag(\d+)/i);
          if (mm2) out.push('TouchDrag' + mm2[1]);
        }
        return out;
      } catch (e) { return []; }
    };

    return { _partStepRows, _delayedGroups, _reactPosRows, relRowsForDraw, _drawsOfGroup };
  }

  global.L2DRows = { createRowQueries, _version: 1 };
})(typeof window !== 'undefined' ? window : globalThis);
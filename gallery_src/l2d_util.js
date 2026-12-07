/* ============================================================
 * l2d_util.js — Live2D 零依赖工具函数（纯计算 / 纯几何）
 *
 * 拆分动机（2026-12-06）：全量扫描 renderLive2D 剩余内部函数后，
 * 挑出引用面 <=3 且不涉及闭包状态的纯函数集合。
 *
 * 铁律：本模块**不读 window、不读 core、不读任何闭包变量**。
 *       唯一例外是 `inView` 需要画布尺寸，用参数传入。
 * ============================================================ */
(function (global) {
  'use strict';

  /* type=3（DRAG_DOWN_ACTION）按住阈值毫秒。
     真源 :992-996：**顶层 time 优先**，action_list[i].time 兜底。 */
  const _type3NeedMs = (at, cell) => {
    if (at && typeof at.time === 'number') return at.time * 1000;
    if (cell && typeof cell.time === 'number') return cell.time * 1000;
    return 0;
  };

  /* 点集 → 轴对齐包围矩形 */
  const rectOf = (pts) => ({
    x0: Math.min(...pts.map(p => p[0])), x1: Math.max(...pts.map(p => p[0])),
    y0: Math.min(...pts.map(p => p[1])), y1: Math.max(...pts.map(p => p[1])),
  });

  /* 矩形是否与画布可视区相交（画布尺寸由调用方传入，不读 wrap） */
  const inView = (r, cw, ch) => r.x1 > 0 && r.x0 < cw && r.y1 > 0 && r.y0 < ch;

  /* 平移量钳制：限制在 max(宽,高)*0.6 内 */
  const clampPanValue = (v, cw, ch) => {
    const lim = Math.max(cw, ch) * 0.6;
    return Math.max(-lim, Math.min(lim, v));
  };

  /* 动作组名 → idle 序号。`idle` 视作 1（与真源 idleIndex 命名一致）。 */
  const _idleNumOf = (g) => {
    try {
      const m = /^idle(\d*)$/.exec(String(g || ''));
      if (!m) return null;
      return m[1] === '' ? 1 : parseInt(m[1], 10);
    } catch (e) { return null; }
  };

  /* 区名规范化：`touch_drag12` → `touchdrag12`（真源 STOGS 的 trigger 用小写无下划线式） */
  const normHit = n => String(n || '').toLowerCase().replace(/^touch_drag(\d+)$/, 'touchdrag$1');

  /* 区名去前缀：`touch_drag12`/`touchdrag12` → `drag12`（与 normHit 同族的字符串规范化） */
  const areaKind = nm => String(nm || '').toLowerCase().replace(/^touch[_]?/, '');

  global.L2DUtil = { _type3NeedMs, rectOf, inView, clampPanValue, _idleNumOf, normHit, areaKind, _version: 4 };
})(typeof window !== 'undefined' ? window : globalThis);
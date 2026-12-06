/* ============================================================
 * l2d_target.js — 参数目标值存储（单一写入出口）
 *
 * 拆分动机（2026-12-06）：`_tvStore` / `_tvAudit` / `_tvWriteN` 三张表
 * 与 Set/Get/Del 三个函数构成一个完整小组——**目标值只有这一个写入出口**
 * （这是本项目"单一写入源"原则的落地）。整体迁出比只迁读删更自洽。
 *
 * ⚠️ 关键契约：`_tvStore` **必须与 `window.__l2DragTarget` 是同一个对象**
 *    （既有验收脚本 `_initOvHold` 等按该名读取），所以这里保留 window 挂载。
 *
 * 依赖：无（纯内存表）。审计用的 `_tvAudit` 仅诊断，不影响行为。
 * ============================================================ */
(function (global) {
  'use strict';

  function createTargetStore(opts) {
    const O = opts || {};
    /* 与页面既有出口共用同一对象（`window.__l2DragTarget`），不可替换 */
    const _tvStore = (global.__l2DragTarget = global.__l2DragTarget || Object.create(null));
    const _tvAudit = Object.create(null);      /* pid → {src: count} */
    const _tvWriteN = { n: 0 };

    /* 目标值写入（唯一出口）。src 只用于诊断，不影响行为。 */
    const targetValueSet = (pid, v, src) => {
      try {
        const p = String(pid == null ? '' : pid);
        if (!p) return false;
        if (typeof v !== 'number' || !isFinite(v)) return false;
        _tvStore[p] = v;
        const s = String(src || 'unknown');
        (_tvAudit[p] = _tvAudit[p] || Object.create(null))[s] =
          ((_tvAudit[p][s] || 0) + 1);
        _tvWriteN.n++;
        return true;
      } catch (e) { return false; }
    };

    const targetValueGet = (pid, fallback) => {
      try {
        const p = String(pid == null ? '' : pid);
        if (!p) return fallback;
        const v = _tvStore[p];
        return (typeof v === 'number' && isFinite(v)) ? v : fallback;
      } catch (e) { return fallback; }
    };

    /* 目标值删除（松手回弹 / 切模型时用） */
    const targetValueDel = (pid, src) => {
      try {
        const p = String(pid == null ? '' : pid);
        if (!p) return false;
        const had = Object.prototype.hasOwnProperty.call(_tvStore, p);
        delete _tvStore[p];
        if (had) {
          const s = String(src || 'unknown');
          (_tvAudit[p] = _tvAudit[p] || Object.create(null))['del:' + s] =
            ((_tvAudit[p]['del:' + s] || 0) + 1);
        }
        return had;
      } catch (e) { return false; }
    };

    /* 清空（切模型时用；保留对象本身，不换引用） */
    const clear = () => {
      for (const k of Object.keys(_tvStore)) delete _tvStore[k];
      for (const k in _tvAudit) delete _tvAudit[k];
      _tvWriteN.n = 0;
    };

    return {
      _tvStore, _tvAudit, _tvWriteN,
      targetValueSet, targetValueGet, targetValueDel, clear,
      storeRef: () => _tvStore,
      auditRef: () => _tvAudit,
      writeCount: () => _tvWriteN.n,
    };
  }

  global.L2DTarget = { createTargetStore, _version: 1 };
})(typeof window !== 'undefined' ? window : globalThis);
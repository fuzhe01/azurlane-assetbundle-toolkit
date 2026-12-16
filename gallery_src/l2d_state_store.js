/* ============================================================
 * l2d_state_store.js — 状态参数容器（有主人的值 / 可重置）
 *
 * 拆分动机（2026-12-16，三条方案完整重构 · 方案②）：
 *   对齐 SIREN `machine.parameterValue` 的建模 —— 每个状态参数是一个
 *   **有主人的容器条目** `{value, startValue, owner, src}`，而不是散落在
 *   endValues / pins / __l2StateOwners 里的裸数字。
 *
 *   ## 为什么这能一次性消掉整类"重置后复活"bug
 *   旧实现靠两道闸门：
 *     · `__l2StateHoldGen`（代次）—— 重置 +1，钉住时比对
 *     · `__l2ResetSkipCapture`（跳过标记）—— 重置后第一次 capture 跳过
 *   两道闸门都是"打补丁"：重置状态的语义没有落在数据上，而是散在计数器里。
 *   容器化之后：重置 = `value=startValue, owner=null`，"没有主人"这个事实
 *   本身就让任何残留的 capture / play(lastGroup) 读不到旧值 ⇒ 闸门可以删。
 *
 *   ## 与既有判据的兼容契约
 *   `window.__l2StateOwners[model][pid]` 仍作为 owner 值的镜像写出（既有
 *   四条判据脚本按该名读），但**容器是权威**：页面侧所有读都改走容器。
 *   镜像只是给验收脚本看的投影，不参与产品逻辑。
 *
 * 依赖：无（纯内存表）。浏览器挂 window.L2DStateStore，node 走 module.exports。
 * ============================================================ */
(function (root, factory) {
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  root.L2DStateStore = api;
})(typeof window !== 'undefined' ? window : globalThis, function () {
  'use strict';

  function createStateStore(opts) {
    const O = opts || {};
    /* model → (pid → {value, startValue, owner, src}) */
    const _models = Object.create(null);
    const _audit = { grants: 0, resets: 0, writes: 0 };

    /* owner 镜像：保持 window.__l2StateOwners 兼容（只读投影） */
    const _mirror = (root) => {
      try {
        const all = (root.__l2StateOwners = root.__l2StateOwners || Object.create(null));
        return all;
      } catch (e) { return Object.create(null); }
    };
    const rootRef = (typeof window !== 'undefined') ? window : globalThis;

    function _model(key) {
      const k = String(key == null ? '' : key);
      if (!k) return null;
      if (!_models[k]) _models[k] = Object.create(null);
      return _models[k];
    }
    function _pid(p) {
      const s = String(p == null ? '' : p);
      return s || null;
    }
    function _num(v) {
      return (typeof v === 'number' && isFinite(v)) ? v : null;
    }

    /**
     * 授予 owner 并写当前值（真源：writer 动作开播那一刻）。
     * 只有 owner 存在，条目才算"有主人"——重置清空 owner 后即失格。
     */
    function grant(model, pid, value, owner, src) {
      const m = _model(model), p = _pid(pid), v = _num(value);
      if (!m || !p || v === null) return false;
      let cell = m[p];
      if (!cell) {
        /* startValue 首次固定：显式传入优先，否则 0（符纸类默认关） */
        const sv = _num(O.startValueFor && O.startValueFor(model, p));
        cell = m[p] = { value: v, startValue: sv !== null ? sv : 0,
                       owner: null, src: '' };
      }
      cell.value = v;
      cell.owner = (owner == null || owner === '') ? null : String(owner);
      cell.src = String(src || 'grant');
      _audit.grants++;
      /* 同步镜像 */
      if (cell.owner) {
        try {
          const all = _mirror(rootRef);
          let mo = all[String(model)];
          if (!mo) mo = all[String(model)] = Object.create(null);
          mo[p] = v;
        } catch (e) {}
      }
      return true;
    }

    /** 只写当前值，不改 owner（capture 阶段同步用）。 */
    function set(model, pid, value, src) {
      const m = _model(model), p = _pid(pid), v = _num(value);
      if (!m || !p || v === null) return false;
      let cell = m[p];
      if (!cell) {
        const sv = _num(O.startValueFor && O.startValueFor(model, p));
        cell = m[p] = { value: v, startValue: sv !== null ? sv : 0,
                       owner: null, src: '' };
      }
      cell.value = v;
      cell.src = String(src || 'set');
      _audit.writes++;
      return true;
    }

    /** 读当前值（不管 owner）。 */
    function get(model, pid, fallback) {
      const m = _model(model), p = _pid(pid);
      if (!m || !p) return fallback;
      const cell = m[p];
      return (cell && _num(cell.value) !== null) ? cell.value : fallback;
    }

    /** 读"有主人"的值：owner 为空 ⇒ 返回 fallback（这是重置能清的关键）。 */
    function getOwned(model, pid, fallback) {
      const m = _model(model), p = _pid(pid);
      if (!m || !p) return fallback;
      const cell = m[p];
      return (cell && cell.owner && _num(cell.value) !== null) ? cell.value : fallback;
    }

    function ownerOf(model, pid) {
      const m = _model(model), p = _pid(pid);
      return (m && p && m[p]) ? m[p].owner : null;
    }

    /** 重置：全部归位到 startValue、清空 owner（对应真源 machine.reset()）。 */
    function reset(model) {
      const k = String(model == null ? '' : model);
      if (!k || !_models[k]) return 0;
      let n = 0;
      for (const p in _models[k]) {
        const cell = _models[k][p];
        cell.value = cell.startValue;
        cell.owner = null;
        cell.src = 'reset';
        n++;
      }
      /* 清镜像 */
      try {
        const all = rootRef.__l2StateOwners;
        if (all && all[k]) for (const p in all[k]) delete all[k][p];
      } catch (e) {}
      _audit.resets++;
      return n;
    }

    function resetAll() {
      let n = 0;
      for (const k in _models) n += reset(k);
      return n;
    }

    /** 每帧写回层用：遍历有主人的条目 [pid, value]。 */
    function ownedEntries(model) {
      const k = String(model == null ? '' : model);
      const m = _models[k];
      const out = [];
      if (!m) return out;
      for (const p in m) {
        const cell = m[p];
        if (cell.owner && _num(cell.value) !== null) out.push([p, cell.value]);
      }
      return out;
    }

    function has(model, pid) {
      const k = String(model == null ? '' : model), p = _pid(pid);
      return !!(k && _models[k] && p && _models[k][p]);
    }

    function clear(model) {
      const k = String(model == null ? '' : model);
      if (k && _models[k]) { delete _models[k]; return true; }
      return false;
    }

    return {
      grant, set, get, getOwned, ownerOf, reset, resetAll,
      ownedEntries, has, clear,
      modelsRef: () => _models,
      auditRef: () => JSON.parse(JSON.stringify(_audit)),
      dump: (model) => {
        const k = String(model == null ? '' : model);
        const m = _models[k]; const out = {};
        if (!m) return out;
        for (const p in m) out[p] = Object.assign({}, m[p]);
        return out;
      },
    };
  }

  return { createStateStore, _version: 1 };
});

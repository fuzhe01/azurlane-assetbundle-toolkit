/* ============================================================
 * l2d_trigger.js — Live2D 触发链的独立模块（冷却 / 互斥锁）
 *
 * 拆分动机（2026-12-06，对照 SIREN `src/dragmachine/machineTrigger.js`）：
 *   原 `renderLive2D` 里的「冷却三件套 + 互斥锁」是一个高度内聚、
 *   只依赖 `sk.key` 的子系统，SIREN 把它放在 machineTrigger.js 里。
 *
 * 真源（`live2ddrag.lua:1326-1352`）：
 *   ```lua
 *   slot1 = 4                                  -- 缺省 limitTime = 4 秒
 *   triggerAction(): nextTriggerTime = limitTime; setTriggerActionFlag(true)
 *   isActionTriggerAble():
 *       if nextTriggerTime - dt >= 0 then nextTriggerTime -= dt; return false end
 *       if isTriggerAtion then return false end
 *       return true
 *   ```
 *   ⇒ 两道闸：① 冷却倒计时（逐帧递减） ② 「动作进行中」互斥锁。
 *
 * 设计：零全局读取，只注入 getSkinKey（锁表按 `皮肤|区名` 分键）。
 * ============================================================ */
(function (global) {
  'use strict';

  /**
   * deps: { getSkinKey: () => string }
   */
  function createCooldown(deps) {
    const getSkinKey = (deps && deps.getSkinKey) || (() => '');

    const _coolUntil = Object.create(null);   /* 冷却：k -> {sec,next,at} */
    const _trigLock = Object.create(null);    /* 真源 `isTriggerAtion`（动作进行中互斥） */
    const L2D_DEFAULT_LIMIT = 4;              /* 真源 `live2ddrag.lua:2  slot1 = 4` */

    /* 倒计时递减：真源在 `isActionTriggerAble` 里按 `Time.deltaTime` 递减。
       这里用 performance.now() 差值（暂停时不推进）。 */
    const _coolTick = (k, now) => {
      const st = _coolUntil[k];
      if (!st) return;
      if (st.next === undefined) { st.next = st.sec; st.at = st.base; }
      const dt = (now - st.at) / 1000;
      st.at = now;
      if (dt > 0) st.next = Math.max(0, st.next - dt);
      if (st.next <= 0) delete _coolUntil[k];
    };

    const _coolBlocked = (draw) => {
      const k = getSkinKey() + '|' + String(draw).toLowerCase();
      const now = performance.now();
      _coolTick(k, now);
      if (_coolUntil[k]) return true;            /* ① 冷却倒计时未走完 */
      if (_trigLock[k]) return true;             /* ② 动作进行中互斥 */
      return false;
    };

    const _coolMark = (draw, sec) => {
      /* 真源 `limitTime = limit_time > 0 and limit_time or 4` ⇒ 未设置也吃 4 秒缺省 */
      const s = (typeof sec === 'number' && sec > 0) ? sec : L2D_DEFAULT_LIMIT;
      const k = getSkinKey() + '|' + String(draw).toLowerCase();
      _coolUntil[k] = { sec: s, next: s, at: performance.now() };
      _trigLock[k] = true;                       /* setTriggerActionFlag(true) */
    };

    /* 动作播完释放互斥锁（真源 setTriggerActionFlag(false) 的调用点：
       :1059 down 分支、:1164 type=10 触发后、:938 checkReset 到期）。
       本页挂在「回落完成」处（_fallbackOnce 里调一次）。 */
    const _coolRelease = (draw) => {
      if (!draw) return;
      delete _trigLock[getSkinKey() + '|' + String(draw).toLowerCase()];
    };

    /* port `resetNextTriggerTime`（真源 live2ddrag.lua:305-307）：nextTriggerTime = 0
       ⇒ 立刻解除冷却。调用者只有 checkResetTriggerTime（type=8 且 at.last ⇒ 松手清零）。
       ⚠️ 不只清倒计时还要清互斥锁（本页两者都在 _coolMark 里置）。 */
    const _coolClear = (draw) => {
      if (!draw) return;
      const k = getSkinKey() + '|' + String(draw).toLowerCase();
      delete _coolUntil[k];
      delete _trigLock[k];
    };

    /* 诊断出口（等价原 `__l2CoolDbg`） */
    const debug = () => ({
      until: Object.keys(_coolUntil),
      lock: Object.keys(_trigLock),
      def: L2D_DEFAULT_LIMIT,
      gameMode: true,
    });

    /* 换模型时清空（原实现每次重建闭包 ⇒ 天然清空） */
    const reset = () => {
      for (const k of Object.keys(_coolUntil)) delete _coolUntil[k];
      for (const k of Object.keys(_trigLock)) delete _trigLock[k];
    };

    return { _coolTick, _coolBlocked, _coolMark, _coolRelease, _coolClear, debug, reset };
  }

  global.L2DTrigger = { createCooldown, _version: 1 };
})(typeof window !== 'undefined' ? window : globalThis);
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
    /* `_releaseGroup` 需要「动作组名 → 驱动它的区名列表」（在 l2d_rows.js 里，延迟取） */
    const getDrawsOfGroup = (deps && deps.getDrawsOfGroup) || (() => (() => []));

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

    /* 某动作组结束 ⇒ 释放驱动它的所有区的互斥锁。
       一个动作组可能被多个区驱动（48 组有此情况），回落时全部释放（保守且等价）。 */
    const _releaseGroup = (g) => {
      try { for (const d of getDrawsOfGroup()(g)) _coolRelease(d); } catch (e) {}
    };

    return { _coolTick, _coolBlocked, _coolMark, _coolRelease, _coolClear, _releaseGroup, debug, reset };
  }

  /**
   * 门控（真源 enable/ignore 白黑名单 + type=12 扩展门区间判定）
   *
   * deps:
   *   getSkinKey()     -> 当前皮肤 key
   *   getRows()        -> 该皮肤 ship_l2d 行数组（KEY2ROWS_CACHE[sk.key]）
   *   getCore12()      -> coreModel（type=12 读参数现值）
   *   getGateEnable()  -> 当前动作的 enable 集合（页面侧 let）
   *   getGateIgnore()  -> 当前动作的 ignore 集合（页面侧 let）
   *
   * ⚠️ `_gateEnable`/`_gateIgnore` 是**页面侧 let 状态**（在 stateApply 里被写），
   *    所以这里只能读，不能拥有——用 getter 注入，避免状态所有权分裂。
   */
  function createGate(deps) {
    const getSkinKey = (deps && deps.getSkinKey) || (() => '');
    const getRows = (deps && deps.getRows) || (() => []);
    const getCore12 = (deps && deps.getCore12) || (() => null);
    const getGateEnable = (deps && deps.getGateEnable) || (() => null);
    const getGateIgnore = (deps && deps.getGateIgnore) || (() => null);
    /* 当前待机号（数字）。真源 `l2dIdleIndex`。
       用于 `idle_enable`/`idle_ignore` 的按待机号选行（live2d.lua:883-900）。 */
    const getIdleIdx = (deps && deps.getIdleIdx) || (() => null);

    /* 动作名 → {enable, ignore} 并集。
       同一动作可能有多行（实测 48 组 draw 重复）⇒ 收集全部匹配行取并集，不取首条即停。 */
    const _gateSets = (g) => {
      try {
        /* 出口必须无条件存在：待机组不调本函数，若只在被调用时创建，
           验收脚本调 __l2GateDbg() 会得 undefined（看起来像机制坏了）。 */
        try {
          if (typeof global.__l2GateDbg !== 'function') {
            const _fn = () => global.__l2GateDbg.last || null;
            global.__l2GateDbg = _fn;
            global.__l2GateDbg.last = null;
          }
        } catch (e) {}
        const rows = getRows() || [];
        let en = null, ig = null;
        let _hits = 0;
        for (const e of rows) {
          const act = e.action || (e.at && e.at.action);
          if (act !== g) continue;
          _hits++;
          const e1 = e.enable, i1 = e.ignore;
          if (Array.isArray(e1) && e1.length) { en = en || new Set(); for (const x of e1) en.add(x); }
          if (Array.isArray(i1) && i1.length) { ig = ig || new Set(); for (const x of i1) ig.add(x); }
        }
        /* 🔴 2026-12-11 补 `idle_enable` / `idle_ignore` 的「按待机号选行」。
           ## 真源 `live2d.lua:883-905`（**两个独立 if 块**，不是同一块里的两侧）
           ```lua
           -- 块① enable 侧
           if slot1 and slot4.idle_enable and #slot4.idle_enable > 0 then
               for _, e in ipairs(slot4.idle_enable) do
                   if e[1] == slot1 then setEnableActions(e[2]) end
               end
           elseif ... active_list ... else setEnableActions(enable) end

           -- 块② ignore 侧（独立判断，与块①无关）
           if slot1 and slot4.idle_ignore and #slot4.idle_ignore > 0 then
               for _, e in ipairs(slot4.idle_ignore) do
                   if e[1] == slot1 then setIgnoreActions(e[2]) end
               end
           elseif ... active_list ... else setIgnoreActions(ignore) end
           ```
           ⚠️ **必须两侧各判各的**（audit-d35-chain P1 指出的缺陷）：
              只给 `idle_enable` 不给 `idle_ignore` 的行 —— enable 侧走 idle 分支，
              ignore 侧应走 else 用 `ignore` 兜底。若用一个共享标志把两侧一起清，
              ignore 会被静默清空 ⇒ 黑名单丢失。
           ⚠️ **未匹配当前待机号时什么都不设**（保持上一次）——
              真源两个调用点前都 `setEnableActions({})` 清空过，
              所以"保持"的是空表 ⇒ 消费侧 `size>0` 判据 ⇒ **不拦**。
              ⇒ 这里给 `null`（不是 `enable`）正确。 */
        let _idleHasE = false, _idleHasI = false;
        let _idleSelE = null, _idleSelI = null, _idleHitE = false, _idleHitI = false;
        try {
          const _ix = getIdleIdx();
          const _ixn = (typeof _ix === 'number' && isFinite(_ix)) ? _ix : null;
          for (const e of rows) {
            const act = e.action || (e.at && e.at.action);
            if (act !== g) continue;
            const te = e.idle_enable, ti = e.idle_ignore;
            const hasE = Array.isArray(te) && te.length > 0;
            const hasI = Array.isArray(ti) && ti.length > 0;
            if (hasE) _idleHasE = true;
            if (hasI) _idleHasI = true;
            if (_ixn === null) continue;
            if (hasE) {
              for (const pair of te) {
                if (!Array.isArray(pair) || pair.length < 2) continue;
                if (Number(pair[0]) !== _ixn) continue;
                _idleSelE = new Set(Array.isArray(pair[1]) ? pair[1] : []);
                _idleHitE = true;
              }
            }
            if (hasI) {
              for (const pair of ti) {
                if (!Array.isArray(pair) || pair.length < 2) continue;
                if (Number(pair[0]) !== _ixn) continue;
                _idleSelI = new Set(Array.isArray(pair[1]) ? pair[1] : []);
                _idleHitI = true;
              }
            }
          }
        } catch (e) {}
        /* 两侧**各自**决定是否覆盖：
           - 有表且命中 ⇒ 用命中值（可能是空 Set）
           - 有表但未命中 ⇒ null（消费侧 size>0 ⇒ 不拦，等价真源"保持空表"）
           - 无表 ⇒ 保留上面按 g 算出的并集（等价真源 elseif/else 分支） */
        if (_idleHasE) en = _idleHitE ? _idleSelE : null;
        if (_idleHasI) ig = _idleHitI ? _idleSelI : null;
        /* 🔴 2026-12-11 删除「type=12 的 ignore 并入 ig」那一段（audit-d35-round2 新发现 #3）

           ## 原来写的是什么
           ```js
           for (const _e12 of rows) {
             if (Number(_e12.at.type) !== 12) continue;
             ig = ig || new Set();
             for (const _x of _e12.ignore) ig.add(_x);
           }
           ```

           ## 为什么必须删（两个独立的理由）

           ① **抵消了上面 P1 的 null 语义**
              本段排在第 214-215 行两侧判定**之后**，
              `ig = ig || new Set()` 会把 P1 刚置的 `null` 重新建成 Set。
              实测：`idle_ignore` 未命中（idle=5，表里只有 3）本应 `ignore=null`（不拦），
              却被拼出 `['UI_X','UI_Y']` ⇒ **真的会拦**。

           ② **它与紧邻的注释自相矛盾**
              下一段（`_gateBlocked` ③）写着：
              「区间不满足 ≠ 拦 —— 那是『这一行规则不适用』，必须逐行判，
                只有区间满足的行其 ignore 才计入。（所以不能全局合并该 ignore。）」
              而这一段做的正是**全局合并**。

           ## type=12 的正确归属
           全部在 `_gateBlocked` ③ 里逐行判（要求 core 参数落在 `num` 区间内才看 ignore）。
           那里已经完整实现，本段纯属多余。

           ## 实测规模（删除前）
           type=12 行 23 条 / 16 皮肤。其中 3 条含本皮肤真实 action 名
           （`ankeleiqi_4/touch_idle1`、`jinshi_2/idle|touch_idle1|touch_idle11`、`meikelunbao_2/idle`）
           ⇒ 真实误拦 3 条；其余 20 条是 UI 动作名，不产生实际拦截、只污染诊断计数。
           ⚠️ 核心区分：加了这段，这 23 条的 ignore **无条件**生效（不看区间）；
              删了这段，只有区间满足时才拦 —— 后者才是真源语义。 */
        /* 只读诊断出口：区分「缓存为空」vs「g 不匹配」vs「数据本身没 enable」。
           必须是**可调用函数 + 内部保存最近快照**，不能是 IIFE 快照（外部调用会 TypeError）。 */
        try {
          const _d = (() => {
            const d = {};
            d.lastG = g;
            d.rowsN = rows.length;
            d.hits = _hits;
            d.enN = en ? en.size : 0;
            d.igN = ig ? ig.size : 0;
            d.skKey = String(getSkinKey());
            d.cacheHasSk = !!getRows();
            d.enable = en ? Array.from(en) : null;
            d.ignore = ig ? Array.from(ig) : null;
            /* 2026-12-11 审核 P2 订正：原注释写「可能是空 Set ⇒ 全拦，必须保留」是**错的**。
   消费侧 _gateBlocked 是 `size > 0 && !has` ⇒ 空 Set = **不拦**；
   真源 live2d.lua:190 同为 `#enablePlayActions > 0`。实现是对的，原注释会误导。 */
            d.idleHasE = _idleHasE;
            d.idleHasI = _idleHasI;
            d.idleHitE = _idleHitE;
            d.idleHitI = _idleHitI;
            d.idleIdx = getIdleIdx();
            return d;
          })();
          if (typeof global.__l2GateDbg !== 'function') {
            const _fn = () => global.__l2GateDbg.last || null;
            global.__l2GateDbg = _fn;
          }
          global.__l2GateDbg.last = _d;
        } catch (e) {}
        return { enable: en, ignore: ig };
      } catch (e) {}
      return { enable: null, ignore: null };
    };

    /* 保留旧签名：返回 ignore 集合 */
    const _gateFor = (g) => {
      const s = _gateSets(g);
      return s.ignore;
    };

    /* 门控裁决：① enable 白名单 ② ignore 黑名单 ③ type=12 区间扩展门 */
    const _gateBlocked = (target) => {
      if (!target) return false;
      const _gateEnable = getGateEnable();
      const _gateIgnore = getGateIgnore();
      /* ① 白名单：enable 非空且目标不在其中 ⇒ 拦（真源 live2d.lua:190） */
      if (_gateEnable && _gateEnable.size > 0 && !_gateEnable.has(target)) return true;
      /* ② 黑名单：ignore 非空且目标在其中 ⇒ 拦（真源 live2d.lua:196） */
      if (_gateIgnore && _gateIgnore.has(target)) return true;
      /* ③ type=12 扩展门区间判定（真源 live2ddrag.lua:1281-1314 checkActionInExtendFlag）
         ⚠️ 语义要精确：区间不满足 ≠ 拦 —— 那是「这一行规则不适用」，
            必须逐行判，只有区间满足的行其 ignore 才计入。
            （所以不能「区间不满足就 return true」，也不能全局合并该 ignore。） */
      try {
        const _rows12 = getRows();
        if (_rows12 && _rows12.length) {
          const _core12 = getCore12();
          if (_core12) {
            for (const _r12 of _rows12) {
              const _at12 = _r12 && _r12.at;
              if (!_at12 || Number(_at12.type) !== 12) continue;
              const _num12 = _at12.num;
              if (!Array.isArray(_num12) || _num12.length < 2) continue;
              const _pn12 = _at12.parameter || null;
              if (!_pn12) continue;
              const _pi12 = _core12.getParameterIndex(String(_pn12));
              if (_pi12 < 0) continue;
              const _pv12 = +_core12.getParameterValueByIndex(_pi12);
              if (!isFinite(_pv12)) continue;
              const _lo12 = +_num12[0], _hi12 = +_num12[1];
              /* 左开右闭：num[0] < v <= num[1] */
              if (!(_lo12 < _pv12 && _pv12 <= _hi12)) continue;
              const _ig12 = _r12.ignore;
              if (Array.isArray(_ig12) && _ig12.length && _ig12.indexOf(target) >= 0) {
                try { global.__l2ExtendBlockedN = (global.__l2ExtendBlockedN || 0) + 1; } catch (e) {}
                return true;
              }
            }
          }
        }
      } catch (e) { try { global.__l2ExtendErr = String(e).slice(0, 120); } catch (e2) {} }
      return false;
    };

    return { _gateSets, _gateFor, _gateBlocked };
  }

  global.L2DTrigger = { createCooldown, createGate, _version: 2 };
})(typeof window !== 'undefined' ? window : globalThis);
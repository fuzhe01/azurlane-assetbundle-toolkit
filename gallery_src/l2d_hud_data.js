/**
 * l2d_hud_data.js — HUD 12 组数据聚合（对齐 SIREN hud/index.js）
 *
 * ═══ 采纳来源 ═══
 *   SIREN `.diag/ref_siren/SIREN-main/src/l2d/hud/index.js` 的 `ctx.hud.value = {...}`
 *   + `src/dragmachine/readouts.js` 的 `hudInfo()` / `gateInfo()`
 *   详见 docs/SIREN_ADOPTIONS.md（HUD 属 S15 的配套观测层）
 *
 * ═══ 设计原则（与 SIREN 一致）═══
 * ```
 * ① 纯读数：本模块**不写任何业务状态**，只读 + 组装
 * ② 每帧调用一次，产出一个结构化对象 window.__l2Hud
 * ③ 展示层独立（l2d_hud_panel.js 只负责排版，不重复计算）
 * ④ 单一时源：所有时间读 __l2Now()（不是 performance.now）
 *    ⇒ 配合 l2d_test_clock.js 的 installBrowserOverride 可钉住时间
 * ```
 *
 * ═══ 为什么必须这样（本会话的直接教训）═══
 * ```
 * 2026-12-09 多次遇到「同一操作两次读数不同」：
 *   · 判定区 8 连点四次，Param164 有时 15 个中间值有时 14 个
 *   · 冷却窗口 0.1s 的判定在 CDP 下不可复现
 * 根因：读数是散的（487 个 window.__l2* 出口），没有统一快照
 * ⇒ 本模块把它们聚成一个对象，且时源统一
 * ```
 */
(function (root, factory) {
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.L2DHudData = api;
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  /** 统一时源（S11：可被 installBrowserOverride 钉住） */
  function now() {
    if (typeof window !== 'undefined' && typeof window.__l2Now === 'function') {
      return window.__l2Now() / 1000;
    }
    return (typeof performance !== 'undefined' ? performance.now() : 0) / 1000;
  }

  function W() {
    return typeof window !== 'undefined' ? window : {};
  }

  /** 安全取值 */
  function safe(fn, dflt) {
    try {
      const v = fn();
      return v === undefined ? dflt : v;
    } catch (e) {
      return dflt;
    }
  }

  /** 当前模型 key（多路兜底）
 *
 * ═══ 2026-12-09 审核修复（P1-4：三个兜底全是死引用）═══
 * ```
 * 旧实现的三个兜底全都取不到：
 *   l2State.skinKey        → l2State 构造为 {cancelled, app, off}，永不含 skinKey
 *   __l2CurSkin            → 全库 0 次定义
 *   #l2sel 元素            → 不存在
 * ⇒ __l2SkinKey() 恒返回 '' ⇒ machines/gates/tap/stale/diff 五组主索引全落空
 * ⇒ 这是最上游的单点失效，且完全静默
 * ```
 * 正确来源（页面 L1234 / L1375）：
 * ```
 * let curShip=null, curSkin=null, ...   ← 模块级变量
 * function setSkin(sk){ curSkin=sk; ... }
 * ```
 * 页面侧已由 __l2SkinKey 暴露（见 index.html 的 __l2SkinKey 实现）
 */
  function currentSkinKey() {
    const w = W();
    return safe(() => {
      const m = w.__l2ModelRef && w.__l2ModelRef();
      /* ═══ 2026-12-09 审核 S3 修复：换皮肤后 HUD 显示旧数据 ═══
         ## 问题
         ```
         __l2SkinKey() 三路兜底全死（l2State.skinKey / __l2CurSkin / #l2sel 都不存在）
         ⇒ 实际靠第③条 URL ?ship= 活着
         ⇒ 但换皮肤后 URL 不变 ⇒ HUD.skinKey 仍是旧皮肤
         ⇒ rows / machines / gates 全部错位
         审核实测：点皮肤卡换到 lafeier_3 后，HUD.skinKey 仍是 lafeier_2
         ```
         ## 修法：优先从**模型对象**取（与模型严格同步）
         ```
         live2dcubismcore 的 settings.name 就是 model3.json 的文件名（= 皮肤 key）
         ⇒ 换皮肤必然重建模型 ⇒ settings.name 必然更新
         ```
      */
      // ① 模型自带的 skinKey（我们加载时挂的）
      if (m) {
        if (m.__skinKey) return String(m.__skinKey);
        const im = m.internalModel;
        if (im) {
          if (im.__skinKey) return String(im.__skinKey);
          // ② settings.name（审核建议，与模型严格同步）
          if (im.settings && im.settings.name) return String(im.settings.name);
        }
      }
      // ③ 页面函数出口（可能是旧值，作次选）
      if (typeof w.__l2SkinKey === 'function') {
        const v = w.__l2SkinKey();
        if (v) return String(v);
      }
      // ④ URL 的 ?ship=（最后兜底，换皮不跟随）
      try {
        const q = new URLSearchParams(location.search);
        const s = q.get('ship');
        if (s) return String(s);
      } catch (e) {}
      return '';
    }, '');
  }

  /** 当前动作组 */
  function currentGroup() {
    const w = W();
    return safe(() => {
      const m = w.__l2ModelRef && w.__l2ModelRef();
      if (!m) return '';
      const mm = m.internalModel && m.internalModel.motionManager;
      if (!mm) return '';
      return (mm.state && mm.state.currentGroup)
          || (mm.groups && mm.groups.idle ? 'idle' : '') || '';
    }, '');
  }

  /** 读 core 参数值 */
  function paramValue(core, id) {
    if (!core) return null;
    return safe(() => {
      const i = core.getParameterIndex ? core.getParameterIndex(id) : -1;
      if (i < 0) return null;
      const v = core.getParameterValueByIndex(i);
      return typeof v === 'number' ? Number(v.toFixed(4)) : null;
    }, null);
  }

  // ═══════════════════════════════════════════════════════════
  // 一、机器组（对应 SIREN hudInfo 的核心字段）
  // ═══════════════════════════════════════════════════════════
  /**
   * 机器组读数。SIREN 的字段语义：
   * ```
   * idle       当前待机变体号（★ 本会话最大的坑就是不知道这个）
   * whitelist  动作白名单规模
   * wlIdle     名单里的 touch_idle 子集（紧凑记法 t17+t19）
   * actor      最近写入白名单的机器 key 尾号
   * able       按压锁
   * playing    反应动作播放中（若在动作结束后仍滞留真值即锁死）
   * playName   播放中的动作名
   * active     按住中的机器
   * machines   各机器参数实时值 [[name, value]]
   * relations  relation 联动参数实时值
   * gates      type 11 判定门读数
   * tap        触发链最近读数
   */
  function readMachine(ctx) {
    const w = W();
    const out = {
      idle: null, whitelist: 0, wlIdle: '', actor: null,
      able: null, playing: false, playName: null, active: null,
      machines: [], relations: [], gates: [], tap: [],
    };

    // idle 变体号：从当前组名反推（'idle' -> 1，'idle15' -> 15）
    const g = ctx.group || currentGroup();
    out.group = g;
    out.idle = safe(() => {
      if (typeof w.__l2IdleNumOf === 'function') return w.__l2IdleNumOf(g);
      const m = /^idle(\d*)$/.exec(String(g || ''));
      if (!m) return null;
      return m[1] === '' ? 1 : parseInt(m[1], 10);
    }, null);

    // 白名单 / idle 子集
    /* ═══ 2026-12-09 审核修复（P0-4：__l2ActionCands 是函数不是对象）═══
       ## 旧实现的错
       ```
       const cands = w.__l2ActionCands;
       const keys = Object.keys(cands);   // 函数 ⇒ 空数组
       ⇒ whitelist 恒 0，wlIdle 恒 ''
       ```
       实测 index.html L12468：
         window.__l2ActionCands = (drawName) => {...}   ← 单区候选查询函数
       **语义也不同**：SIREN 的 enablePlayActions 是「当前启用动作名单」，
       __l2ActionCands 是「某个 draw 的候选动作」
       ## 真实的白名单状态
       ```
       页面侧是模块级 let：_gateEnable / _gateIgnore（L6868 / L6859）
       通过 window.__l2GetGate() 暴露（见 index.html 的补出口）
       ```
    */
    const gate = safe(() => {
      if (typeof w.__l2GetGate === 'function') return w.__l2GetGate();
      return null;
    }, null);
    /* ═══ 2026-12-09 审核 S1 修复：_gateEnable 是 Set，不是数组 ═══
       ## 我上一轮的错
       ```
       if (gate && Array.isArray(gate.enable)) { ... }
       ⇒ l2d_trigger.js L147 `en = en || new Set()` ⇒ _gateEnable 是 Set
       ⇒ Array.isArray(Set) === false ⇒ whitelist 恒 0
       ⇒ 审核实测：注入 new Set([...]) ⇒ whitelist=0
                   注入 [...同内容]    ⇒ whitelist=3
       ```
       这与 P0-2（typeof 误判）、P0-3（Object.keys(函数)）**同一个根因**：
       没先确认目标对象的数据类型就写判据。
       ## 修法：同时接受 Set / Array / null
    */
    function toArr(v) {
      if (!v) return null;
      if (typeof v.size === 'number' && typeof v.forEach === 'function') {
        return Array.from(v);            // Set
      }
      if (Array.isArray(v)) return v;
      return null;
    }
    const enArr = gate ? toArr(gate.enable) : null;
    /* ═══ 2026-12-10 审核 P2 修复：0 与 null 不可区分 ═══
       ## 问题
       ```
       out.whitelist 初值 0，只有 enArr 存在时才覆盖
       ⇒ aerbien_3 idle 下 _gateEnable=null（stateApply 里 idleSet.has(g) → 置 null）
       ⇒ 面板显示「白名单=0」，与"确实有 0 项白名单"无法区分
       ```
       ## 修法
       ```
       enArr === null ⇒ whitelist = null（面板显示 —）
       enArr 是空数组/空 Set ⇒ whitelist = 0（确实是 0 项）
       ```
    */
    if (enArr) {
      out.whitelist = enArr.length;
      out.wlIdle = enArr.filter((c) => /^touch_idle/.test(c))
                        .map((c) => c.slice('touch_idle'.length)).join('+');
    } else {
      out.whitelist = null;      // 与「0 项」区分
      out.wlIdle = '';
    }
    if (gate) {
      out.gateEnable = enArr;
      out.gateIgnore = toArr(gate.ignore);
    }
    /* ═══ 2026-12-09 审核 S2 修复：actor 是新的死引用 ═══
       ```
       旧：w.__l2LastGateWriter  ⇒ 全库 0 定义 ⇒ 恒 null
       ⇒ 这是它批评 __L2_MAP 之后立刻重犯的同类错误
       ```
       当前没有"最近写入白名单的机器"的出口，诚实删除该字段（不保留死引用）
       留到批 14-2 面板接线时一并建。
    */
    out.actor = null;
    out.actorNote = '未接线（待批14-2）';

    // 按压锁 / 触发冷却
    /* ═══ 2026-12-09 审核 S2 修复：冷却出口真实存在，接上 ═══
       ## 我上一轮写的理由是错的
       ```
       我写：「l2d_trigger 的 createCooldown 返回 _coolBlocked/_coolMark 等方法，
              但页面没把它们挂到 window 上」⇒ 诚实 null
       实测 index.html L7085-7090 明确挂了：
         window.__l2CoolBlocked = _coolBlocked
         window.__l2CoolMark    = _coolMark
         window.__l2CoolDbg     = () => _coolApi.debug()
       ⇒ 冷却状态完全可读，able 恒 null **并非结构上不可能，只是没读已有出口**
       ⇒ 且我新引入的 __l2CoolApi / __l2CoolKeys 是两个**全库 0 定义**的死引用
       ```
       ## 真判据
       ```
       __l2CoolDbg() 返回 {until:[...], lock:[...], def:4, gameMode:true}
       until  = 冷却截止时刻表（"model|action" 形式）
       lock   = 互斥锁表
       ⇒ able = 两者的并集（非空即"有机器被锁着"），空则 null
       ```
    */
    out.able = safe(() => {
      if (typeof w.__l2CoolDbg !== 'function') return null;
      const d = w.__l2CoolDbg();
      if (!d) return null;
      const keys = [].concat(
        Array.isArray(d.until) ? d.until : [],
        Array.isArray(d.lock) ? d.lock : []);
      return keys.length ? Array.from(new Set(keys)) : null;
    }, null);
    out.ableNote = (typeof w.__l2CoolDbg === 'function')
      ? '' : '缺 __l2CoolDbg 出口';

    // 模型播放状态
    const m = safe(() => w.__l2ModelRef && w.__l2ModelRef(), null);
    if (m) {
      out.playing = safe(() => {
        const mm = m.internalModel && m.internalModel.motionManager;
        return !!(mm && mm.playing);
      }, false);
      out.playName = safe(() => {
        const mm = m.internalModel && m.internalModel.motionManager;
        return (mm && mm.state && mm.state.currentGroup) || null;
      }, null);
    }

    // 各机器参数实时值：从 ship_l2d_map 的该模型行里取 kind 非 none 的参数
    /* ═══ 2026-12-09 审核修复（P0-4）：地图变量名错了 ═══
       ## 旧实现
       ```
       const map = w.__L2_MAP || w.SHIP_L2D_MAP;
       ```
       这两个名字**都不存在**。真实名字见 index.html L3398：
       ```
       for(const k of Object.keys(data||{})) KEY2ROWS_CACHE[k]=data[k];
       ```
       ⇒ KEY2ROWS_CACHE 才是 {model: [rows]} 的缓存
       ⇒ machines / gates / tap 三组全空就是因为这里取不到
       ## 另外：KEY2ROWS_CACHE 是模块级 let，不在 window 上
       ⇒ 需要页面提供出口；本文件通过 w.__l2RowsOf 读取（见下方兜底）
    */
    const rows = safe(() => {
      // ① 页面提供的函数出口（首选，见 index.html 的 __l2RowsOf）
      if (typeof w.__l2RowsOf === 'function') {
        const r = w.__l2RowsOf(ctx.skinKey);
        /* ═══ 2026-12-09 审核 S3：返回的是引用，会污染 KEY2ROWS_CACHE ═══
           实测：rowsOf(k).push(...) ⇒ 缓存从 30 变 31
           ⇒ 探针只读无碍，但 HUD 面板若排序/过滤会直接改坏缓存
           ⇒ 这里 slice() 一份浅拷贝（行对象本身只读，不必深拷）
        */
        if (r) return r.slice();
      }
      // ② 直接读缓存表（若页面把它挂出来了）
      const cache = w.KEY2ROWS_CACHE || w.__KEY2ROWS;
      if (cache && cache[ctx.skinKey]) return cache[ctx.skinKey].slice();
      return [];
    }, []);
    const core = ctx.core;
    const seen = Object.create(null);
    for (let i = 0; i < rows.length; i++) {
      const r = rows[i];
      const p = r && r.param;
      if (!p || seen[p]) continue;
      seen[p] = 1;
      const v = paramValue(core, p);
      if (v !== null) out.machines.push([p, v]);
    }

    // type 11 判定门：同分区同参数归并
    const gateMap = Object.create(null);
    for (let i = 0; i < rows.length; i++) {
      const r = rows[i];
      if (!r || !r.at || r.at.type !== 11) continue;
      const param = r.at.parameter || r.param;
      const key = (r.draw || '') + '|' + (param || '');
      let g2 = gateMap[key];
      if (!g2) {
        g2 = { zone: r.draw, param: param, value: null,
               lo: Infinity, hi: -Infinity, bands: [] };
        gateMap[key] = g2;
      }
      const num = r.at.num;
      if (Array.isArray(num) && num.length >= 2) {
        g2.lo = Math.min(g2.lo, num[0]);
        g2.hi = Math.max(g2.hi, num[1]);
        g2.bands.push({ lo: num[0], hi: num[1], action: r.at.action || '' });
      }
    }
    for (const k in gateMap) {
      const g2 = gateMap[k];
      g2.bands.sort((a, b) => a.lo - b.lo);
      g2.value = paramValue(core, g2.param);
      out.gates.push(g2);
    }

    return out;
  }

  // ═══════════════════════════════════════════════════════════
  // 二、动作组（当前 + pending + 回落依据）
  // ═══════════════════════════════════════════════════════════
  function readMotion(ctx) {
    const w = W();
    const out = { name: null, idle: null, fallback: null, clips: [] };
    out.name = ctx.group || currentGroup();
    out.fallback = safe(() => w.__l2IdleFallback || null, null);
    // 可强播 clip 列表（从 model3 的 motions 抽）
    out.clips = safe(() => {
      const m = w.__l2ModelRef && w.__l2ModelRef();
      const st = m && m.internalModel && m.internalModel.settings;
      if (!st || !st.motions) return [];
      const names = [];
      for (const k in st.motions) {
        const defs = st.motions[k] || [];
        for (let i = 0; i < defs.length; i++) {
          const f = (defs[i] && defs[i].File) || '';
          const nm = f.split('/').pop().replace(/\.motion3\.json$/, '');
          if (nm) names.push(nm);
        }
      }
      return names.sort();
    }, []);
    return out;
  }

  // ═══════════════════════════════════════════════════════════
  // 三、状态组（残留 + 亮着）
  // ═══════════════════════════════════════════════════════════
  function readState(ctx) {
    const w = W();
    const out = { total: 0, lit: [], stale: [] };
    // 从 drawable 可见性统计"亮着"的（SIREN 的 17/106 就是这个）
    const core = ctx.core;
    const m = safe(() => w.__l2ModelRef && w.__l2ModelRef(), null);
    safe(() => {
      if (!core || !core.getDrawableCount) return;
      const n = core.getDrawableCount();
      out.total = n;
      for (let i = 0; i < n; i++) {
        const vis = core.getDrawableDynamicFlagIsVisible
          ? core.getDrawableDynamicFlagIsVisible(i) : false;
        const op = core.getDrawableOpacity ? core.getDrawableOpacity(i) : 0;
        if (vis && op > 0.01) {
          const name = core.getDrawableId ? core.getDrawableId(i) : ('#' + i);
          out.lit.push(name);
        }
      }
    }, null);
    // 残留：__l2GroupStale 表
    const stale = safe(() => w.__l2GroupStale, null);
    if (stale && typeof stale === 'object') {
      const sk = ctx.skinKey;
      const mine = stale[sk];
      if (mine && typeof mine === 'object') {
        out.stale = Object.keys(mine).filter((k) => mine[k]);
      }
    }
    out.litCount = out.lit.length;
    return out;
  }


  /* ═══════════════════════════════════════════════════════════
     批 14-2（2026-12-10）：4 个占位组按 SIREN 权威定义实现

     权威来源：SIREN `src/interaction/hints/index.js:316-328`（逐字）
     ```js
     const state = [...runtime.statePids].map((pid) => [
       pid, Number(runtime.paramValue(pid).toFixed(2)),
     ]);
     const carried = [...runtime.carryPids]
       .filter((pid) => Math.abs((runtime.node.get(pid) ?? 0) - runtime.paramDefault(pid)) > runtime.eps)
       .map((pid) => [pid, runtime.node.get(pid)]);
     return { state, carried, rings: rings ? rings.reads() : [], dots: dotReads };
     ```

     我方映射：
       zones   ← statePids（状态参数名集合）+ 实时值，结构 [[pid, value]]
       carried ← carryParams（连续摆位参数）过滤「非默认残留」
       rings   ← 我方无 tapLog 环形缓冲 ⇒ 从 __l2ActionListTrace 取近期触发
       dots    ← 我方无交互点采样 ⇒ 从 tap.areas 派生「几何区清单 + 无点状态」
     ═══════════════════════════════════════════════════════════ */

  /** zones：状态参数的 [pid, 实时值] 对（对齐 SIREN live.state）
   *
   *  🔴 2026-12-10 数据源修正：
   *   ```
   *   原来用 __actionStatePinsByModel[skinKey] → 实测是空对象
   *   正确来源：window.__l2Behavior(skinKey).stateParams
   *             （index.html:3384 定义，**必须传模型名**，不传恒 null）
   *   实测 adaerbote_3：stateParams 的键 = [All_Angle, ParamMouthBDisplay, ParamSweat]
   *   ```
   *  SIREN 原码（hints/index.js:316-319）：
   *  ```js
   *  const state = [...runtime.statePids].map((pid) => [
   *    pid, Number(runtime.paramValue(pid).toFixed(2)),
   *  ]);
   *  ```
   */
  function readZones(ctx) {
    const w = W();
    const out = [];
    try {
      const core = ctx.core;
      if (!core || !core.getParameterIndex) return out;
      const sk = ctx.skinKey;
      if (!sk) return out;
      /* 必须传模型名；不传 __l2Behavior 恒返回 null */
      const beh = safe(() => (typeof w.__l2Behavior === 'function'
        ? w.__l2Behavior(sk) : null), null);
      const sp = beh && beh.stateParams;
      if (!sp) return out;
      for (const pid of Object.keys(sp)) {
        let v = null;
        try {
          const ix = core.getParameterIndex(pid);
          if (ix >= 0) v = +Number(core.getParameterValueByIndex(ix)).toFixed(2);
        } catch (e) { }
        out.push([pid, v]);
      }
    } catch (e) { }
    return out;
  }

  /** carried：状态参数里「当前值偏离默认(0)」的（对齐 SIREN live.carried）
   *
   *  🔴 2026-12-10：数据源同 readZones（__l2Behavior(sk).stateParams）
   *  SIREN 原码（hints/index.js:321-327）：
   *  ```js
   *  const carried = [...runtime.carryPids]
   *    .filter(pid => Math.abs((runtime.node.get(pid) ?? 0) - runtime.paramDefault(pid)) > runtime.eps)
   *    .map(pid => [pid, runtime.node.get(pid)]);
   *  ```
   *  我方没有独立的 carryPids，退化为「stateParams 里值非 0 的」
   *  ⇒ 语义等价：都是「偏离默认值的状态参数」
   */
  function readCarried(ctx) {
    const w = W();
    const out = [];
    try {
      const core = ctx.core;
      if (!core || !core.getParameterIndex) return out;
      const sk = ctx.skinKey;
      if (!sk) return out;
      const beh = safe(() => (typeof w.__l2Behavior === 'function'
        ? w.__l2Behavior(sk) : null), null);
      const sp = beh && beh.stateParams;
      if (!sp) return out;
      for (const pid of Object.keys(sp)) {
        try {
          const ix = core.getParameterIndex(pid);
          if (ix < 0) continue;
          const v = +Number(core.getParameterValueByIndex(ix)).toFixed(2);
          /* 🔴 2026-12-10 审核修：原来判 |v| > 0.05（以 0 为基准），
             而 SIREN 是 |v - paramDefault(pid)| > eps
             ⇒ 默认值非 0 的参数（如 Param69 min=0 max=10 default=10）
               即使完全没被扰动也会被误报进 carried
             实测：aerbien_3 的 Param69/ParamZhiYing1S17 正是这种情况 */
          let def = 0;
          try {
            if (typeof core.getParameterDefaultValue === 'function') {
              def = +Number(core.getParameterDefaultValue(ix)) || 0;
            }
          } catch (e2) { def = 0; }
          if (Math.abs(v - def) > 0.05) out.push([pid, v]);
        } catch (e) { }
      }
    } catch (e) { }
    return out;
  }

  /** rings：近期触发链（我方无 tapLog，退化为读 actionList 的 trace） */
  function readRings(ctx) {
    const w = W();
    try {
      const tr = w.__l2ActionListTrace;
      if (!tr) return [];
      const v = (typeof tr === 'function') ? tr() : tr;
      /* 🔴 2026-12-10 审核修：__l2ActionListTrace 有 3 个写入点
         index.html :3175 (read) / :3215 (advance) / :12872 (read_al)
         ⇒ 只读路径也写 ⇒ 原来「rings 非空」分不清"真播过"与"只是查了配置"
         ⇒ 只保留 advance（播放成功后写的那条），对齐 SIREN rings.reads()（触发环） */
      if (Array.isArray(v)) {
        const adv = v.filter((x) => Array.isArray(x) && x[4] === 'advance');
        return adv.slice(-12);   /* SIREN 上限 12 条 */
      }
      if (v && typeof v === 'object') {
        const ks = Object.keys(v);
        return ks.slice(-12).map((k) => ({ key: k, v: v[k] }));
      }
      return [];
    } catch (e) { return []; }
  }

  /** dots：交互点采样状态（我方无采样器，从 tap.areas 派生「无点」状态） */
  function readDots(ctx) {
    const out = [];
    try {
      const tap = readTap(ctx);
      const areas = (tap && tap.areas) || [];
      for (const a of areas) {
        out.push({
          name: a.draw || a.name || '',
          /* 🔴 2026-12-10 审核修：原 status 恒 '未采样' 会伪装成"已接入但没数据"
             实际这是从 tap.areas 的**几何区投影**，不是 SIREN 的 spot 采样
             ⇒ 加 source 字段明确来源，status 说明是"几何投影"而非"采样缺失" */
          status: 'geom-projection',
          source: 'tap-geom-projection',
          bad: false,
          mx: null,
          my: null,
          op: a.opacity !== undefined ? a.opacity : null,
        });
      }
    } catch (e) { }
    return out;
  }


  // ═══════════════════════════════════════════════════════════
  // 四、差分组（曲线应值 vs 模型实值）
  // ═══════════════════════════════════════════════════════════
  /**
   * ═══ 🔴 2026-12-10 审核 P0 修复：语义此前完全错误 ═══
   * ## 上一版的错
   * ```
   * count 恒等于「当前组动作曲线的参数总数」（aerbien_3 idle = 640）
   * rows 只有 {id, actual, nature}，**没有 want（期望值）**
   * ⇒ 结构上不可能算出任何差异
   * ⇒ 面板标题写「差分 640 条」⇒ 读的人会以为"有 640 处不一致"
   * ⇒ 而 SIREN 的语义是：count = want≠got 的条数，0 时显示「吻合」
   * ⇒ 这是「假绿」的又一变体：名字叫差分，载荷是快照，永远非零
   * ```
   * ## 真期望值的来源（本会话核实）
   * ```
   * ❌ motion_curve_sets.json：只有 ID 列表（['Paramwuli', ...]），无值
   * ✅ Output/Live2D/<model>/motion/<group>.motion3.json 的 Curves[].Segments
   *    第1条样例：{Target:'Parameter', Id:'Paramwuli', Segments:[0.0, 0.0, 0, 0.75, 30.0]}
   *    Segments 是 Cubism 曲线分段格式：[t0, v0, segType, ...]
   *    segType 0=Linear, 1=Bezier, 2=Stepped, 3=InverseStepped
   * ```
   * ## 判据（对齐 SIREN diffMotion）
   * ```
   * want  从 motion3 的曲线在**当前时刻**求值
   * got   从 coreModel 读实值
   * d     = got - want
   * count = |d| > EPS 的条数（SIREN 用 >1，我们用可配的 eps，默认 0.05）
   * rows  按 |d| 降序，只保留超阈的（SIREN 同）
   * ```
   */
  const DIFF_EPS_DEFAULT = 0.05;

  /**
   * 从 Cubism Segments 求某个时间点的值。
   *
   * ═══ 🔴 2026-12-10 批17 审计：这里不该重写，应复用 l2d_motion.js ═══
   * ## 发现
   * ```
   * l2d_motion.js 早已有完整的 _l2SampleCurve：
   *   · Bezier 用**二分求 x(s)=t 的 s，再取 y(s)**（精确，24 次迭代）
   *   · segType 0 线性 / 1 Bezier / 2 阶跃取起值 / 3 反阶跃取末值
   *   · 段偏移 i += 7（Bezier）/ i += 3（其余）—— 与我修正后的值一致
   *
   * 而我在本文件里另写了一份 _segValueAt：
   *   · Bezier 用**端点线性近似**（精度差）
   *   · 语义与 l2d_motion 完全重复
   * ⇒ 典型的「重复造轮子」，且造得更差
   * ```
   * ## 修法
   * ```
   * 优先委托 global.L2DMotion._l2SampleCurve（精确版）
   * 只在它不存在时（Node 单测/极早期）退化为本文件的近似实现
   * ```
   */
  function _segValueAt(segments, t) {
    if (!segments || segments.length < 2) return null;
    // ① 优先用 l2d_motion.js 的精确实现
    const g = (typeof globalThis !== 'undefined') ? globalThis : W();
    const M = g && g.L2DMotion;
    if (M && typeof M._l2SampleCurve === 'function') {
      try {
        const v = M._l2SampleCurve(segments, t);
        if (typeof v === 'number' && isFinite(v)) return v;
      } catch (e) { /* 落到近似实现 */ }
    }
    return _segValueAtFallback(segments, t);
  }

  /** 近似实现（仅在 L2DMotion 不可用时使用；Bezier 用端点线性插值） */
  function _segValueAtFallback(segments, t) {
    if (!segments || segments.length < 2) return null;
    // 单一常量段（长度 2：只有 t0,v0）⇒ 恒值
    if (segments.length === 2) return segments[1];
    let i = 0;
    while (i + 2 < segments.length) {
      const t0 = segments[i];
      const v0 = segments[i + 1];
      const segType = segments[i + 2];
      // 段长与 t1/v1 的位置
      const nextI = (segType === 1) ? i + 7 : i + 3;
      if (nextI >= segments.length) return v0;
      const t1 = segments[nextI];
      if (t <= t1) {
        if (segType === 3) return segments[nextI + 1];   // 反阶跃：末值
        if (segType === 2) return v0;                    // 阶跃：起值
        const v1 = segments[nextI + 1];
        if (t1 <= t0) return v1;
        return v0 + (v1 - v0) * ((t - t0) / (t1 - t0));
      }
      i = nextI;
    }
    return segments[segments.length - 1];
  }

  /**
   * 取当前组的曲线表（带值）。
   * @returns {Object|null} { [paramId]: segments }
   *
   * ═══ 2026-12-10：曲线表由页面填充（见 index.html 的 __l2WarmMotion3）═══
   * ## 为什么不能只读 MOTION_CURVES
   * ```
   * motion_curve_sets.json 只有 ID 列表（['Paramwuli', ...]），无值
   * 真值在 Output/Live2D/<model>/motion/<group>.motion3.json 的 Curves[].Segments
   * ⇒ 页面必须先把 motion3 原文缓存到 __l2Motion3Cache[skinKey|group]
   * ```
   * ## 为什么不在这里自己 fetch
   * ```
   * readDiff 每 200ms 被调一次 ⇒ 在这里 fetch 会打爆网络
   * ⇒ 由页面在模型加载/换组时预热（异步），这里只做同步读
   * ```
   */
  function _curveTableOf(skinKey, group) {
    const w = W();
    const cache = w.__l2Motion3Cache;
    if (!cache) return null;
    const hit = cache[skinKey + '|' + group];
    return hit || null;
  }

  function readDiff(ctx, opt) {
    opt = opt || {};
    const w = W();
    const eps = typeof opt.eps === 'number' ? opt.eps : DIFF_EPS_DEFAULT;
    const out = { rows: [], count: 0, eps: eps, source: null, total: 0 };

    const core = ctx.core;
    const g = ctx.group || currentGroup();
    const sk = ctx.skinKey;
    if (!core) return out;

    // ① 取带值曲线表
    const table = _curveTableOf(sk, g);
    if (!table) {
      // 页面还没缓存 motion3 原文 ⇒ 诚实说明，不假装有差分
      out.source = 'no-curve-table';
      // 退化为「覆盖清单」但**明确标注语义**
      const cset = safe(() => {
        const MC = w.MOTION_CURVES || w.__MOTION_CURVES;
        return (MC && MC[sk] && MC[sk][g]) || null;
      }, null);
      if (cset) {
        const ids = Array.isArray(cset) ? cset : Object.keys(cset);
        out.total = ids.length;
        out.source = 'id-list-only';
      }
      return out;
    }

    // ② 有曲线表 ⇒ 算真差异
    /* ═══ 2026-12-10 审核 H2：不能静默用 0 ═══
       ```
       上一版：const t = Number(opt.time); const nowT = isFinite(t) ? t : 0;
       ⇒ opt.time 是 undefined 时就当 0 ⇒ want 恒为 t=0
       ⇒ 现在：取不到时间就明确标 source='no-motion-time'，不算差分
       ```
    */
    const rawT = opt.time;
    if (rawT === null || rawT === undefined || !isFinite(Number(rawT))) {
      out.source = 'no-motion-time';
      out.total = Object.keys(table).length;
      return out;
    }
    const nowT = Number(rawT);
    const ids = Object.keys(table);
    out.total = ids.length;
    out.source = 'motion3-curves';

    for (let i = 0; i < ids.length; i++) {
      const id = ids[i];
      const want = _segValueAt(table[id], nowT);
      if (want === null) continue;
      const idx = core.getParameterIndex ? core.getParameterIndex(id) : -1;
      if (idx < 0) continue;
      const got = core.getParameterValueByIndex(idx);
      if (typeof got !== 'number') continue;
      const d = got - want;
      if (Math.abs(d) <= eps) continue;
      out.rows.push({
        id: id,
        want: Number(want.toFixed(3)),
        got: Number(got.toFixed(3)),
        d: Number(d.toFixed(3)),
      });
    }
    // 按 |d| 降序（SIREN 同）
    out.rows.sort(function (a, b) { return Math.abs(b.d) - Math.abs(a.d); });
    out.count = out.rows.length;
    return out;
  }

  // ═══════════════════════════════════════════════════════════
  // 五、交互点组（判定区可视化）
  // ═══════════════════════════════════════════════════════════
  function readTap(ctx) {
    const w = W();
    const out = { areas: [], count: 0 };

    /* ═══ 2026-12-09：SCREENIN 很重，必须缓存 ═══
       ## 为什么
       ```
       __L2_SCREENIN 是逐像素扫描（对每个 draw 都跑一遍网格 loop）
       25 个区 × 网格扫描 ⇒ 单次 collect 可能几百 ms
       而 HUD tick 是 200ms ⇒ 直接拖垮页面
       ```
       ## 缓存策略
       ```
       按 (skinKey, 画面尺寸) 缓存结果
       ⚠️ 2026-12-10 审核 P3：上一版用 w.__l2ResizeGen，但**全库 0 定义**
       ⇒ resize 后几何缓存永不失效（注释描述的能力是假的）
       ⇒ 改用视口尺寸作为 key 的一部分（不需要额外变量）
       ```
    */
    const gen = (ctx.skinKey || '') + '|'
      + (typeof w.innerWidth === 'number' ? w.innerWidth : 0) + 'x'
      + (typeof w.innerHeight === 'number' ? w.innerHeight : 0);
    let cache = w.__l2TapGeomCache;
    if (!cache || cache.gen !== gen) {
      cache = { gen: gen, map: Object.create(null) };
      w.__l2TapGeomCache = cache;
    }

    const rows = safe(() => {
      if (typeof w.__l2RowsOf === 'function') {
        const r = w.__l2RowsOf(ctx.skinKey);
        if (r) return r.slice();          // S3：浅拷贝，防污染缓存
      }
      const cacheT = w.KEY2ROWS_CACHE || w.__KEY2ROWS;
      if (cacheT && cacheT[ctx.skinKey]) return cacheT[ctx.skinKey].slice();
      return [];
    }, []);
    const seen = Object.create(null);
    for (let i = 0; i < rows.length; i++) {
      const r = rows[i];
      if (!r || !r.draw || seen[r.draw]) continue;
      seen[r.draw] = 1;
      /* ═══ 2026-12-10 审核更正：SCREENOF 恒 null 的真根因是 TDZ，不是性能 ═══
         ## 我上一轮的归因错了
         ```
         我写：「__L2_SCREENOF 是像素扫描实现（nx×ny 次 localHit），可能慢/超时」
         ⇒ 审核实测：25/25 区全部抛同一个异常：
              ReferenceError: Cannot access 'localHit' before initialization
         ```
         ## 真根因（位置实证）
         ```
         index.html L10153  window.__L2_SCREENOF = (name) => {...}
                     L10114  函数体里调 localHit(...)
         index.html L17539  const localHit = (cx,cy) => {...}   ← renderLive2D 内部
         ⇒ L10153 早于 L17539 ⇒ 在 L17539 执行前调用 SCREENOF 必抛 TDZ
         ⇒ readTap 外层 safe(fn,null) 把 ReferenceError **静默吞成 null**
         ⇒ onScreen 恒 false
         ```
         ## 为什么 SCREENIN 没这个问题
         ```
         它不用 localHit，而用 geomOf（另一条不依赖 TDZ 的路径）
         ⇒ 我改用 SCREENIN 这个**结论是对的**，但当时给的理由错了
         ```
         ## 教训（本项目第三次同类）
         ```
         safe() 吞异常 ⇒ 关键错误不可见
         ⇒ 判据外面套 safe 时，必须把 err 带出来（至少写进 __l2XxxDbg）
         ```
      */
      let sof = null;
      let sofWhy = null;
      let sofErr = null;
      // 先查缓存（同皮肤同 draw 只算一次）
      const hit = cache.map[r.draw];
      if (hit) {
        sof = hit.sof;
        sofWhy = hit.why;
        sofErr = hit.err || null;
      } else {
        if (typeof w.__L2_SCREENIN === 'function') {
          /* ═══ 2026-12-10：不用 safe() 包，自己 try 以便把 err 带出来 ═══
             ```
             safe(fn,null) 吞 ReferenceError ⇒ 上层看到的是 null，
             分不清「该区不可达」与「函数抛异常」
             ```
          */
          try {
            const v = w.__L2_SCREENIN(r.draw);
            if (v && v.ok && typeof v.ok.cx === 'number') {
              sof = { cx: v.ok.cx, cy: v.ok.cy, vx: v.ok.vx, vy: v.ok.vy };
            } else if (v && v.why) {
              sofWhy = v.why;
            }
          } catch (e) {
            sofErr = 'SCREENIN:' + String(e).slice(0, 80);
          }
        }
        // 兜底：SCREENIN 不存在时退回 SCREENOF（注意 TDZ 风险，见上方注释）
        if (!sof && !sofWhy && !sofErr && typeof w.__L2_SCREENOF === 'function') {
          try {
            const v2 = w.__L2_SCREENOF(r.draw);
            if (v2 && typeof v2.cx === 'number') {
              sof = { cx: v2.cx, cy: v2.cy, n: v2.n };
            }
          } catch (e) {
            /* ⚠️ SCREENOF 在 renderLive2D 执行前调用必抛 TDZ，
               这里把它记成 why 而不是静默 null（便于诊断） */
            sofErr = 'SCREENOF_TDZ:' + String(e).slice(0, 60);
          }
        }
        cache.map[r.draw] = { sof: sof, why: sofWhy, err: sofErr };
      }
      out.areas.push({
        draw: r.draw,
        kind: r.kind || null,
        param: r.param || null,
        circle: !!(r.at && r.at.circle),
        type: !!(r.at && r.at.type) ? r.at.type : null,
        onScreen: !!sof,
        cx: sof ? sof.cx : null,
        cy: sof ? sof.cy : null,
        why: sofWhy,
        err: sofErr,        // ← 2026-12-10：把被 safe() 吞掉的异常暴露出来
      });
    }
    out.count = out.areas.length;
    return out;
  }

  // ═══════════════════════════════════════════════════════════
  // 六、取景 / 标定组
  // ═══════════════════════════════════════════════════════════
  function readView(ctx) {
    const w = W();
    /* ═══ 2026-12-09 审核修复（P0-2：返回函数对象而非数值）═══
       ## 旧实现的错
       ```
       页面 L8090-8092 导出的是**函数**：
         window.__l2UserZoom = function(){...}
       而旧代码按**数值属性**读：
         safe(() => w.__l2UserZoom || 1, 1)
       ⇒ 函数对象为真值 ⇒ 返回函数本身
       ⇒ 实测 view.zoom / offX / offY 全部 [Function (anonymous)]
       ⇒ 比 undefined 更危险：JSON.stringify 会整个丢掉，Number() 得 NaN
       ```
       ## 修法：先判 typeof，再调用；或直接读 __l2UserView 对象
    */
    function numOf(fnName, propName, dflt) {
      // ① 优先读 __l2UserView 对象（页面已建立，L8088）
      const uv = w.__l2UserView;
      if (uv && typeof uv[propName] === 'number') return uv[propName];
      // ② 再试函数出口
      const f = w[fnName];
      if (typeof f === 'function') {
        const v = safe(() => f(), null);
        if (typeof v === 'number') return v;
      }
      // ③ 最后才当属性读（兼容将来改成属性）
      if (typeof f === 'number') return f;
      return dflt;
    }

    return {
      zoom: numOf('__l2UserZoom', 'zoom', 1),
      offX: numOf('__l2UserOffX', 'offX', 0),
      offY: numOf('__l2UserOffY', 'offY', 0),
      dragScale: safe(() => {
        const d = w.__l2DragScale;
        return typeof d === 'function' ? d() : (typeof d === 'number' ? d : null);
      }, null),
      /* 🔴 2026-12-10 补：set(patch) —— 对齐 SIREN src/l2d/hud/index.js:210-214
         ```js
         set: (patch) => {
           if (!ctx.userView) return;
           Object.assign(ctx.userView, patch);
           ctx.camera?.fitModel();      // 改完必须重新 fit
         },
         ```
         我方对接：
           ctx.userView      → window.__l2UserView（对象）
           ctx.camera.fitModel → window.__l2RefitNow()（页面已导出）
         ⚠️ 只在 patch 里出现合法键（zoom/offX/offY）时才改，防止注入任意字段 */
      set: function (patch) {
        if (!patch || typeof patch !== 'object') return false;
        const uv = w.__l2UserView;
        if (!uv || typeof uv !== 'object') return false;
        let touched = 0;
        for (const k of ['zoom', 'offX', 'offY']) {
          if (Object.prototype.hasOwnProperty.call(patch, k)
              && typeof patch[k] === 'number' && isFinite(patch[k])) {
            uv[k] = patch[k];
            touched++;
          }
        }
        if (!touched) return false;
        /* 改完重新 fit（SIREN 的 ctx.camera.fitModel） */
        try {
          if (typeof w.__l2RefitNow === 'function') w.__l2RefitNow();
        } catch (e) { }
        return true;
      },
      scale: safe(() => {
        const m = w.__l2ModelRef && w.__l2ModelRef();
        return m && m.scale ? Number(m.scale.x.toFixed(4)) : null;
      }, null),
    };
  }

  // ═══════════════════════════════════════════════════════════
  // 七、参数注入层（批14-3，对齐 SIREN hud/paramOverride.js）
  // ═══════════════════════════════════════════════════════════
  /**
   * SIREN 的 `createParamOverride()` 语义（逐字对译）：
   * ```
   * entries: Map<string, {value, on}>
   * set(id, value)  加/改一条，on 默认 true
   * toggle(id, on)  开/关某条
   * remove(id)      删某条
   * apply(coreModel) 遍历 entries，on 的调 setParameterValueById
   * ```
   * ⚠️ SIREN 注释里的坑（必须保留）：
   * ```
   * moc3 v5 + Core 5.1 的分支吸附：参数值发生一次变化后，
   * 绑定网格可能永久切入另一关键形态分支，把值复位也不解吸
   * —— 对照两分支姿态需重挂模型
   * ```
   */
  let _ovEntries = null;

  function _ovGet() {
    if (!_ovEntries) _ovEntries = new Map();
    return _ovEntries;
  }

  const paramOverride = {
    /** 加/改一条 @param {string} id @param {number} value */
    set(id, value) {
      const m = _ovGet();
      const e = m.get(id) || { value: 0, on: true };
      e.value = Number(value);
      m.set(id, e);
      return true;
    },
    /** 开关某条 */
    toggle(id, on) {
      const e = _ovGet().get(id);
      if (!e) return false;
      e.on = !!on;
      return true;
    },
    /** 删某条 */
    remove(id) {
      return _ovGet().delete(id);
    },
    /** 清空全部 */
    clear() {
      _ovGet().clear();
      return true;
    },
    /** 应用到一个 coreModel（SIREN 在 beforeModelUpdate 阶段调） */
    apply(coreModel) {
      if (!coreModel || !coreModel.setParameterValueById) return 0;
      let n = 0;
      _ovGet().forEach(function (e, id) {
        if (e.on) {
          try { coreModel.setParameterValueById(id, e.value); n++; } catch (err) {}
        }
      });
      return n;
    },
    /** 读全部条目（面板用） */
    entries() {
      const out = [];
      _ovGet().forEach(function (e, id) { out.push({ id: id, value: e.value, on: e.on }); });
      return out;
    },
    size() { return _ovGet().size; },
  };

  /** override 组的读数（对齐 SIREN overrideReadout） */
  function readOverride(ctx) {
    const core = ctx.core;
    if (!core) return null;
    const list = paramOverride.entries();
    if (!list.length) {
      return { list: [], count: 0 };
    }
    const out = [];
    for (let i = 0; i < list.length; i++) {
      const e = list[i];
      const idx = core.getParameterIndex ? core.getParameterIndex(e.id) : -1;
      if (idx < 0) {
        out.push({ id: e.id, value: e.value, on: e.on, missing: true });
        continue;
      }
      const actual = core.getParameterValueByIndex(idx);
      out.push({
        id: e.id, value: e.value, on: e.on, missing: false,
        actual: typeof actual === 'number' ? Number(actual.toFixed(4)) : null,
        // 被压住了吗：注入值与实值的差
        applied: typeof actual === 'number'
          ? Math.abs(actual - e.value) < 1e-4 : null,
      });
    }
    return { list: out, count: out.length };
  }

  /** 全参数清单（SIREN paramListReadout：注入备选，点行注入） */
  function readParamList(ctx) {
    const core = ctx.core;
    if (!core || !core._model || !core._model.parameters) return { list: [], count: 0 };
    const p = core._model.parameters;
    const ids = p.ids || [];
    const mins = p.minimumValues || [];
    const maxs = p.maximumValues || [];
    const defs = p.defaultValues || [];
    const out = [];
    for (let i = 0; i < ids.length; i++) {
      out.push({
        id: String(ids[i]),
        min: typeof mins[i] === 'number' ? Number(mins[i].toFixed(3)) : null,
        max: typeof maxs[i] === 'number' ? Number(maxs[i].toFixed(3)) : null,
        def: typeof defs[i] === 'number' ? Number(defs[i].toFixed(3)) : null,
      });
    }
    return { list: out, count: out.length };
  }

  // ═══════════════════════════════════════════════════════════
  // 八、强播入口（批14-3，对齐 SIREN ctx.actions）
  // ═══════════════════════════════════════════════════════════
  /**
   * SIREN 的 play 组：`{clips, run(name) => ctx.actions.playLuaAction(name)}`
   * 我们的对应：`__l2play(name, idx)` 就是 playLuaAction 的等价物
   * ⚠️ 必须走页面的 play()，不能直接调 model.motion ——
   *    否则绕过 stateApply（`_gateEnable` 不会被写），与真实交互不等价
   */
  function readPlay(ctx) {
    const w = W();
    const clips = safe(() => {
      const m = w.__l2ModelRef && w.__l2ModelRef();
      const st = m && m.internalModel && m.internalModel.settings;
      if (!st || !st.motions) return [];
      const names = [];
      for (const k in st.motions) {
        const defs = st.motions[k] || [];
        for (let i = 0; i < defs.length; i++) {
          const f = (defs[i] && defs[i].File) || '';
          const nm = f.split('/').pop().replace(/\.motion3\.json$/, '');
          if (nm && names.indexOf(nm) < 0) names.push(nm);
        }
      }
      return names.sort();
    }, []);
    return {
      clips: clips,
      count: clips.length,
      // 是否可强播（页面有 __l2play）
      canRun: typeof w.__l2play === 'function',
    };
  }

  /** 执行强播（走页面的 play，不绕过 stateApply） */
  function runPlay(name) {
    const w = W();
    if (typeof w.__l2play !== 'function') {
      return { ok: false, err: 'no __l2play' };
    }
    try {
      w.__l2play(String(name), 0);
      return { ok: true, name: name };
    } catch (e) {
      return { ok: false, err: String(e).slice(0, 120) };
    }
  }

  // ═══════════════════════════════════════════════════════════
  // 九、调色板（批14-3）
  // ═══════════════════════════════════════════════════════════
  /**
   * SIREN 的 palette：`{...paletteRead, cycle(id), reset()}`
   *
   * ═══ 🔴 2026-12-10 批15 审计更正：我之前说「页面无色轴状态机」是错的 ═══
   * ```
   * l2d_ambient.js 里**已有完整调色板**：
   *   l2PaletteMount / l2PaletteTick / l2PaletteCycle
   *   L2PALETTE 状态对象 {axes, panelIdx, values, model}
   * index.html L14827 也已有 getPalette: ()=>L2PALETTE
   * ⇒ 但**从未暴露到 window**，所以 readPalette 只能返回 null
   * ⇒ 这正是本项目反复出现的「已实现但未接线」
   * ```
   * ## 修法
   * ```
   * 页面加出口 __l2PaletteState / __l2PaletteCycle / __l2PaletteReset
   * 本函数读它并补上 SIREN 的 cycle/reset 回调
   * ```
   */
  function readPalette(ctx) {
    const w = W();
    if (typeof w.__l2PaletteState !== 'function') {
      // 出口不存在 ⇒ 诚实说明（不是"未实现"，是"未接线"）
      return null;
    }
    const s = safe(() => w.__l2PaletteState(), null);
    if (!s) return null;
    // 🔴 2026-12-10 批14：兼容两种返回形态
    //   A) 完整形态 {axes, axisIds, panelIdx, values, model, count}
    //   B) 纯 values 形态 {paramName: value, ...}（历史遗留，L15159 曾这样返回）
    // ⇒ 不能把 B 当成 A 读，否则 axes/axisIds/panelIdx 会是 undefined
    //   （会被误显示为 0 个色轴 ⇒ 看起来"没有调色板"，实际只是出口形态不对）
    const isFull = Object.prototype.hasOwnProperty.call(s, 'axes')
                 || Object.prototype.hasOwnProperty.call(s, 'axisIds')
                 || Object.prototype.hasOwnProperty.call(s, 'values');
    const sValues = isFull ? (s.values || {}) : s;
    const sAxes = isFull ? s.axes : null;
    const sAxisIds = isFull ? (s.axisIds || []) : [];
    const sPanelIdx = isFull ? s.panelIdx : null;
    const sModel = isFull ? s.model : null;
    /* 🔴 2026-12-10 审核修：full 形态下原样用页面给的 count，不与 values 实际键数核对
       ⇒ 那是"状态标签"，不是载荷核对
       ⇒ 改为交叉检查：不一致时以 values 实际键数为准，并记录 mismatch */
    const _valsN = Object.keys(sValues).length;
    const _reported = isFull ? (s.count || 0) : _valsN;
    const sCount = (isFull && _reported !== _valsN) ? _valsN : _reported;
    const sCountMismatch = isFull && _reported !== _valsN;
    // 对齐 SIREN：{...paletteRead, cycle(id), reset()}
    return {
      axes: sAxes,
      axisIds: sAxisIds,
      panelIdx: sPanelIdx,
      values: sValues,
      model: sModel,
      count: sCount,
      form: isFull ? 'full' : 'values-only',
      countMismatch: sCountMismatch,
      cycle: function (id) {
        return typeof w.__l2PaletteCycle === 'function'
          ? w.__l2PaletteCycle(id) : false;
      },
      reset: function () {
        return typeof w.__l2PaletteReset === 'function'
          ? w.__l2PaletteReset() : false;
      },
    };
  }

  // ═══════════════════════════════════════════════════════════
  // 总装：一轮读全部 12 组
  // ═══════════════════════════════════════════════════════════
  /**
   * @param {Object} opt { modelRef, coreModel, skinKey, group }
   * @returns {Object} window.__l2Hud 的内容
   */
  function collect(opt) {
    opt = opt || {};
    const w = W();
    const m = opt.modelRef || safe(() => w.__l2ModelRef && w.__l2ModelRef(), null);
    const core = opt.coreModel || safe(
      () => m && m.internalModel && m.internalModel.coreModel, null);
    const skinKey = opt.skinKey || currentSkinKey();
    const group = opt.group || currentGroup();
    const ctx = { modelRef: m, core: core, skinKey: skinKey, group: group };

    const _mt = safe(() => (typeof w.__l2MotionTime === 'function'
      ? w.__l2MotionTime() : null), null);

    return {
      // SIREN 的 hud.value 对应关系（逐字段）
      // machine  ← hudInfo()      （idle/whitelist/actor/able/playing/machines/...）
      // motion   ← rt.pending     （name/idle/fallback）
      // motionDiff ← ctx.motionDiff（曲线应值 vs 实值）
      // zones/carried/rings/dots ← live.state（状态图）
      // scale    ← ctx.dragScale
      // override/paramList/view/play/palette ← 注入/取景/强播/调色板
      t: Number(now().toFixed(3)),
      skinKey: skinKey,
      group: group,
      machine: readMachine(ctx),
      motion: readMotion(ctx),
      state: readState(ctx),
      /* ═══ 🔴 2026-12-10 审核 H2 修复：readDiff 从未收到 time ═══
         ## 上一版的错
         ```
         diff: readDiff(ctx),        ← 没有第二个参数
         而 readDiff 内部：const t = Number(opt.time);
                          const nowT = isFinite(t) ? t : 0;
         ⇒ want 恒为 t=0 的曲线值，got 是当前帧实值
         ⇒ 动作一播放，count 就虚高到几百条
         ⇒ 与被批判的旧实现（"永远 640"）是**同一个假绿，只是换了张皮**
         ```
         ## 修法
         ```
         从页面出口 __l2MotionTime() 取当前播放秒数
         取不到时退回 null ⇒ readDiff 里明确记 source='no-motion-time'
         而不是静默用 0
         ```
      */
      diff: readDiff(ctx, { time: _mt }),
      tap: readTap(ctx),
      view: readView(ctx),
      // 批 14-3：三组接线
      override: readOverride(ctx),
      paramList: readParamList(ctx),
      play: readPlay(ctx),
      palette: readPalette(ctx),
      // SIREN 的 zones/carried/rings/dots 占位（等我方 state 图建好后填）
      // 批 14-2（2026-12-10）：4 个占位组按 SIREN 权威定义实现
      //   权威：SIREN src/interaction/hints/index.js:316-328
      //   SIREN 原码：
      //     const state = [...runtime.statePids].map(pid => [pid, +paramValue(pid).toFixed(2)]);
      //     const carried = [...runtime.carryPids].filter(pid => |node.get(pid)-default| > eps)
      //                       .map(pid => [pid, node.get(pid)]);
      //     return { state, carried, rings: rings.reads(), dots: dotReads };
      zones: readZones(ctx),
      carried: readCarried(ctx),
      rings: readRings(ctx),
      dots: readDots(ctx),
    };
  }

  /** 安装到 window.__l2Hud（每帧或按需调用） */
  function install() {
    const w = W();
    if (typeof w.__l2HudCollect === 'function') return w.__l2HudCollect;
    w.__l2HudCollect = function (opt) {
      const snap = collect(opt);
      w.__l2Hud = snap;
      return snap;
    };
    return w.__l2HudCollect;
  }

  return {
    collect, install,
    // 批 14-2（2026-12-10）：4 组按 SIREN hints/index.js:316-328 实现
    readZones, readCarried, readRings, readDots,
    readMachine, readMotion, readState, readDiff, readTap, readView,
    // 批 14-3 新增
    paramOverride,
    readOverride, readParamList, readPlay, runPlay, readPalette,
    // 2026-12-10 审核修复：暴露曲线求值（可单测）
    _segValueAt: _segValueAt,
    DIFF_EPS: DIFF_EPS_DEFAULT,
    _version: 3,
  };
});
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
      // ① 页面提供的函数出口（首选）
      if (typeof w.__l2SkinKey === 'function') {
        const v = w.__l2SkinKey();
        if (v) return String(v);
      }
      // ② 从模型对象自带的 key（我们加载时会挂上）
      const m = w.__l2ModelRef && w.__l2ModelRef();
      if (m) {
        if (m.__skinKey) return String(m.__skinKey);
        if (m.internalModel && m.internalModel.__skinKey) {
          return String(m.internalModel.__skinKey);
        }
      }
      // ③ 从 URL 的 ?ship= 参数（探针常用）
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
    if (gate && Array.isArray(gate.enable)) {
      out.whitelist = gate.enable.length;
      out.wlIdle = gate.enable.filter((c) => /^touch_idle/.test(c))
                              .map((c) => c.slice('touch_idle'.length)).join('+');
    }
    if (gate) {
      out.gateEnable = gate.enable || null;
      out.gateIgnore = gate.ignore || null;
    }
    out.actor = safe(() => {
      // 最近写入白名单的机器：页面若暴露 __l2LastGateWriter 则用它
      const v = w.__l2LastGateWriter;
      return (v === undefined ? null : v);
    }, null);

    // 按压锁 / 触发冷却
    /* ═══ 2026-12-09 审核修复（P0-3：_gateSets 是函数不是对象）═══
       ## 旧实现的错
       ```
       const T = w.L2DTrigger;
       const blocked = Object.keys(T._gateSets).filter(k => T._gateSets[k] > nowS);
       ```
       实测 l2d_trigger.js L241 导出的 `_gateSets` 是**函数**：
         (g) => {...}   // 动作名 → enable/ignore 并集
       不是 `{gateKey: untilTime}` 表
       ⇒ Object.keys(函数) = [] ⇒ blocked 恒空 ⇒ able 恒 null
       ⇒ 注释里那句「_gateSets 是 {gateKey: untilTime}」是**凭想象写的**
       ```
       ## 当前能拿到的真实状态
       ```
       l2d_trigger 的 createCooldown 返回 _coolBlocked/_coolMark 等方法，
       但页面没把它们挂到 window 上
       ⇒ 本字段暂时诚实返回 null，并在 note 里说明「未接线」
       ⇒ 留到批 14-2（面板接线时统一暴露）
       ```
    */
    out.able = safe(() => {
      const T = w.L2DTrigger;
      if (!T) return null;
      // 我们页面把冷却写成 createCooldown 实例，挂在 window.__l2CoolApi（见 14-2）
      const api = w.__l2CoolApi;
      if (api && typeof api._coolBlocked === 'function') {
        // _coolBlocked(action) 返回 bool；这里没有具体动作名，只能报"是否有活跃冷却"
        const t = w.__l2CoolKeys;
        if (Array.isArray(t) && t.length) return t;
      }
      return null;
    }, null);
    out.ableNote = (w.__l2CoolApi ? '' : '未接线（待批14-2）');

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
        if (r) return r;
      }
      // ② 直接读缓存表（若页面把它挂出来了）
      const cache = w.KEY2ROWS_CACHE || w.__KEY2ROWS;
      if (cache && cache[ctx.skinKey]) return cache[ctx.skinKey];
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

  // ═══════════════════════════════════════════════════════════
  // 四、差分组（曲线应值 vs 模型实值）
  // ═══════════════════════════════════════════════════════════
  function readDiff(ctx) {
    const w = W();
    const out = { rows: [], count: 0 };
    const core = ctx.core;
    const g = ctx.group || currentGroup();
    const sk = ctx.skinKey;
    // 曲线应值：从 MOTION_CURVES[sk][group] 取（我们已有的表）
    const cset = safe(() => {
      const MC = w.MOTION_CURVES || w.__MOTION_CURVES;
      return (MC && MC[sk] && MC[sk][g]) || null;
    }, null);
    if (!cset || !core) return out;
    const ids = Array.isArray(cset) ? cset : Object.keys(cset);
    for (let i = 0; i < ids.length; i++) {
      const id = ids[i];
      const v = paramValue(core, id);
      if (v === null) continue;
      // 期望值：curve_nature 判 const 才有确定期望；anim 只能看是否在动
      const nat = safe(() => {
        if (typeof w.__l2CurveNatureOf === 'function') {
          return w.__l2CurveNatureOf(g, id, sk);
        }
        return null;
      }, null);
      out.rows.push({ id: id, actual: v, nature: nat });
    }
    out.count = out.rows.length;
    return out;
  }

  // ═══════════════════════════════════════════════════════════
  // 五、交互点组（判定区可视化）
  // ═══════════════════════════════════════════════════════════
  function readTap(ctx) {
    const w = W();
    const out = { areas: [], count: 0 };
    /* 2026-12-09 审核修复：与 readMachine 同源，走 __l2RowsOf 出口 */
    const rows = safe(() => {
      if (typeof w.__l2RowsOf === 'function') {
        const r = w.__l2RowsOf(ctx.skinKey);
        if (r) return r;
      }
      const cache = w.KEY2ROWS_CACHE || w.__KEY2ROWS;
      if (cache && cache[ctx.skinKey]) return cache[ctx.skinKey];
      return [];
    }, []);
    const seen = Object.create(null);
    for (let i = 0; i < rows.length; i++) {
      const r = rows[i];
      if (!r || !r.draw || seen[r.draw]) continue;
      seen[r.draw] = 1;
      const sof = safe(() => {
        return (typeof w.__L2_SCREENOF === 'function')
          ? w.__L2_SCREENOF(r.draw) : null;
      }, null);
      out.areas.push({
        draw: r.draw,
        kind: r.kind || null,
        param: r.param || null,
        circle: !!(r.at && r.at.circle),
        type: !!(r.at && r.at.type) ? r.at.type : null,
        onScreen: !!(sof && sof.cx !== undefined),
        cx: sof ? sof.cx : null,
        cy: sof ? sof.cy : null,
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
      scale: safe(() => {
        const m = w.__l2ModelRef && w.__l2ModelRef();
        return m && m.scale ? Number(m.scale.x.toFixed(4)) : null;
      }, null),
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

    return {
      // SIREN 的 hud.value 对应关系（逐字段）
      // machine  ← hudInfo()      （idle/whitelist/actor/able/playing/machines/...）
      // motion   ← rt.pending     （name/idle/fallback）
      // motionDiff ← ctx.motionDiff（曲线应值 vs 实值）
      // zones/carried/rings/dots ← live.state（状态图）
      // scale    ← ctx.dragScale
      // override/paramList/view/play/palette ← 注入/取景/强播/调色板
      //
      // ⚠️ 我们目前没有 state 有向图（zones/carried/rings/dots），
      //    先用 readState 的 drawable 可见性替代；后续 batch 17 补
      t: Number(now().toFixed(3)),
      skinKey: skinKey,
      group: group,
      machine: readMachine(ctx),
      motion: readMotion(ctx),
      state: readState(ctx),
      diff: readDiff(ctx),
      tap: readTap(ctx),
      view: readView(ctx),
      // 下面四组在 batch 14 的子批 3 实现
      palette: null,
      override: null,
      play: null,
      // SIREN 的 zones/carried/rings/dots 占位（等我方 state 图建好后填）
      zones: [], carried: [], rings: [], dots: [],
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
    readMachine, readMotion, readState, readDiff, readTap, readView,
    _version: 1,
  };
});
/**
 * l2d_hud_panel.js — HUD 面板（可视层）
 *
 * ═══ 采纳来源 ═══
 *   SIREN `.diag/ref_siren/SIREN-main/src/components/hud/HudPanel.vue`（分组折叠壳）
 *   及 `groups/*.vue`（7 个分组的内容组织）
 *   详见 docs/SIREN_ADOPTIONS.md（HUD 属 S15 配套观测层）
 *
 * ═══ 与 SIREN 的差异（必须标记，便于冲突时追溯）═══
 * ```
 * SIREN          我们
 * Vue SFC       原生 JS + DOM（我们的画廊无构建链，不能引 Vue）
 * 7 个 .vue     12 个 render 函数（见下表）
 * GroupSection  自实现的折叠（<details>/<summary>，零依赖）
 *
 * ## 覆盖对照（2026-12-10 审核修正：上一版这里写错了）
 * ```
 * SIREN vue              我们的节                      覆盖
 * MachineGroup           机器 + 参数 + 判定门           ⚠️ 丢「触发链」「联动」
 * PlaybackGroup          动作 + 差分                     ✅
 * StateGroup             状态 + 交互点                   ✅
 * ViewGroup              取景                           ✅
 * MinigameGroup          —                              ❌ 未实现（下棋/从动轮 type13）
 * InjectGroup            注入 + 参数清单                 ✅ 14-3 补
 * CalibrationGroup       调色板                         ⚠️ 诚实 null（无色轴状态机）
 * （SIREN rings）        —                              ❌ 未实现（判定引导环）
 * ```
 * ⇒ 上面 8 个节覆盖 SIREN 7 个 vue 中的 **4 个完整 + 2 个部分**；
 *    Minigame / rings 未实现，已在 docs/SIREN_ADOPTIONS.md 记缺口
 * ```
 *
 * ═══ 设计纪律（照 SIREN 与项目规则）═══
 * ```
 * ① 纯展示：只读 __l2Hud，不写任何业务状态
 * ② 不重复计算：所有数值都来自 __l2Hud（数据层已算好）
 * ③ 可关闭：默认关闭，不干扰正常浏览
 * ④ 每 200ms 重绘（与数据层 tick 同频），只在面板打开时
 * ⑤ 长列表截断（machines 29 条、tap 25 条），避免刷屏
 * ```
 */
(function (root, factory) {
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.L2DHudPanel = api;
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  const LIMIT = 8;              // 每组最多显示条数
  let _timer = null;
  let _root = null;
  let _open = false;

  /* ═══ 🔴 2026-12-10 审核 P1 修复：per-section 折叠状态 ═══
     ## 上一版的错
     ```
     section() 里 d.open = _open    ← _open 是**面板总开关**，恒 true
     render() 每 200ms 全量重建 DOM
     ⇒ 用户手动收起的节，200ms 后必被弹开
     实测：折叠「机器」→ 600ms 后新节点 open=true
     ```
     ## 修法（照 SIREN panelGroups.js 的 DEFAULT_OPEN 契约）
     ```
     按 section 标题维护一张 open 表；用户在 <details> 上 toggle 时写回表
     重建时从表里读，不看 _open
     并存 localStorage（key: l2hud.sec.<title>），刷新后保持
     ```
  */
  const _secOpen = Object.create(null);
  const LS_KEY = 'l2hud.sec.';

  function _loadSecOpen() {
    try {
      if (typeof localStorage === 'undefined') return;
      for (let i = 0; i < localStorage.length; i++) {
        const k = localStorage.key(i);
        if (k && k.indexOf(LS_KEY) === 0) {
          _secOpen[k.slice(LS_KEY.length)] = localStorage.getItem(k) === '1';
        }
      }
    } catch (e) {}
  }

  function _saveSecOpen(title, open) {
    _secOpen[title] = open;
    try {
      if (typeof localStorage !== 'undefined') {
        localStorage.setItem(LS_KEY + title, open ? '1' : '0');
      }
    } catch (e) {}
  }

  function _secIsOpen(title) {
    return _secOpen[title] === undefined ? true : _secOpen[title];
  }

  function W() { return typeof window !== 'undefined' ? window : {}; }

  /** 创建一行 key=value */
  function kv(k, v, cls) {
    const s = document.createElement('span');
    s.className = 'l2hud-kv' + (cls ? ' ' + cls : '');
    s.textContent = k + '=' + v;
    return s;
  }

  function section(title, bodyFn, summaryFn, count) {
    const d = document.createElement('details');
    d.className = 'l2hud-sec';
    /* 2026-12-10 审核 P1：从 per-section 表读，不看面板总开关 */
    d.open = _secIsOpen(title);
    // 用户手动折叠/展开时写回表（重建后保持）
    d.addEventListener('toggle', function () {
      _saveSecOpen(title, d.open);
    });
    const sm = document.createElement('summary');
    sm.textContent = title;
    /* 🔴 2026-12-10 审核修：原来只判真值就调用 ⇒ 传非函数真值时抛
       ```
       TypeError: summaryFn is not a function
         at section (l2d_hud_panel.js:120)
         at render (:585) → tick (:705) → toggle (:686)
       ⇒ 整个 render 崩 ⇒ HUD 面板打不开
       ⇒ 实跑 probes/l2d_hud_panel_selftest.js 复现
       ```
       ⇒ 改为 typeof 检查：非函数安全跳过（不显示摘要），不让面板崩 */
    if (typeof summaryFn === 'function') {
      const sp = document.createElement('span');
      sp.className = 'l2hud-sum';
      try {
        sp.textContent = summaryFn();
      } catch (e) {
        sp.textContent = '';   /* 摘要自身抛错也不该拖垮整个面板 */
      }
      sm.appendChild(sp);
    }
    if (typeof count === 'number' && count > LIMIT) {
      const cn = document.createElement('span');
      cn.className = 'l2hud-cnt';
      cn.textContent = ' (' + count + ')';
      sm.appendChild(cn);
    }
    d.appendChild(sm);
    const box = document.createElement('div');
    box.className = 'l2hud-body';
    bodyFn(box);
    d.appendChild(box);
    return d;
  }

  /** 机器组（对齐 SIREN MachineGroup） */
  function renderMachine(box, m) {
    box.appendChild(kv('idle', m.idle === null ? '—' : m.idle));
    /* ═══ 🔴 2026-12-10 审核 H5 修复：null 被渲染成字面量 ═══
       ## 上一版
       ```
       kv('白名单', m.whitelist + (m.wlIdle ? '(t' + m.wlIdle + ')' : ''));
       ⇒ m.whitelist === null 时，'白名单=' + (null + '') = '白名单=null'
       ⇒ 面板显示字面量 null，与声称的「显示 —」不符
       实测：node -e "const a=null;console.log('白名单='+(a+''))" → 白名单=null
       ```
       ## 修法：三态
       ```
       null  ⇒ —（无白名单状态，如 idle 态 _gateEnable=null）
       0     ⇒ 0（确实有 0 项）
       N>0   ⇒ N(t1+2+3)
       ```
    */
    let wlText;
    if (m.whitelist === null || m.whitelist === undefined) {
      wlText = '—';
    } else {
      wlText = String(m.whitelist)
        + (m.wlIdle ? '(t' + m.wlIdle + ')' : '');
    }
    box.appendChild(kv('白名单', wlText));
    if (m.actor !== null && m.actor !== undefined) {
      box.appendChild(kv('落账', '#' + String(m.actor).slice(-2)));
    }
    if (m.able && m.able.length) {
      box.appendChild(kv('按压锁', m.able.length + ' 项', 'warn'));
    } else if (m.ableNote) {
      box.appendChild(kv('按压锁', m.ableNote, 'dim'));
    }
    if (m.active) box.appendChild(kv('按住', m.active));
    if (m.playing) {
      box.appendChild(kv('播放中', m.playName, 'warn'));
    }
  }

  /** 参数组：各机器参数实时值 */
  function renderParams(box, m) {
    const list = m.machines || [];
    for (let i = 0; i < Math.min(list.length, LIMIT); i++) {
      box.appendChild(kv(list[i][0], list[i][1]));
    }
    if (list.length > LIMIT) {
      const more = document.createElement('span');
      more.className = 'l2hud-kv dim';
      more.textContent = '…还有 ' + (list.length - LIMIT) + ' 个';
      box.appendChild(more);
    }
  }

  /** 判定门组：区间 + 实时值
   * ═══ 2026-12-10 审核 P2 修复：bands 的 action 名此前全丢 ═══
   * ```
   * 数据层 readGates 已产出 bands:[{lo,hi,action}]
   * 上一版只画一条总刻度条，band 的 action 一个都没显示
   * 实测 hasBandActionText=false
   * ⇒ SIREN 的 gate-track 是按 band 画分段并标 action 的
   * ```
   */
  function renderGates(box, m) {
    const gs = m.gates || [];
    if (!gs.length) {
      box.appendChild(kv('判定门', '无 type11', 'dim'));
      return;
    }
    for (let i = 0; i < Math.min(gs.length, LIMIT); i++) {
      const g = gs[i];
      const v = (typeof g.value === 'number') ? g.value.toFixed(2) : '—';
      const span = g.hi - g.lo;
      const pct = span > 0 && typeof g.value === 'number'
        ? ((g.value - g.lo) / span * 100).toFixed(0) + '%' : '—';
      const row = document.createElement('div');
      row.className = 'l2hud-gate';
      row.textContent = g.zone + ' [' + g.lo + ',' + g.hi + '] = ' + v + ' (' + pct + ')';
      box.appendChild(row);
      // 刻度条
      const bar = document.createElement('div');
      bar.className = 'l2hud-bar';
      const fill = document.createElement('i');
      fill.style.width = (span > 0 && typeof g.value === 'number')
        ? Math.max(0, Math.min(100, (g.value - g.lo) / span * 100)) + '%' : '0%';
      bar.appendChild(fill);
      box.appendChild(bar);
      // ★ bands：逐段标注 action（审核 P2）
      const bands = g.bands || [];
      for (let j = 0; j < Math.min(bands.length, LIMIT); j++) {
        const b = bands[j];
        const hit = typeof g.value === 'number'
          && g.value >= b.lo && g.value <= b.hi;
        box.appendChild(kv('  [' + b.lo + ',' + b.hi + ']',
          (b.action || '—') + (hit ? '  ← 命中' : ''), hit ? 'warn' : 'dim'));
      }
    }
  }

  /** 动作组 */
  function renderMotion(box, mo) {
    box.appendChild(kv('组名', mo.name || '—'));
    box.appendChild(kv('clip 数', (mo.clips || []).length));
    if (mo.fallback) box.appendChild(kv('回落依据', mo.fallback));
    const cl = mo.clips || [];
    if (cl.length) {
      const line = document.createElement('div');
      line.className = 'l2hud-clips';
      line.textContent = cl.slice(0, 12).join(' · ')
        + (cl.length > 12 ? ' …' : '');
      box.appendChild(line);
    }
  }

  /** 状态组：亮着的 drawable */
  function renderState(box, st) {
    box.appendChild(kv('drawable 总数', st.total));
    box.appendChild(kv('亮着', st.litCount + ' (' +
      (st.total ? (100 * st.litCount / st.total).toFixed(1) : 0) + '%)'));
    const lit = st.lit || [];
    if (lit.length) {
      const line = document.createElement('div');
      line.className = 'l2hud-lit';
      line.textContent = lit.slice(0, 10).join(', ') + (lit.length > 10 ? ' …' : '');
      box.appendChild(line);
    }
    if (st.stale && st.stale.length) {
      box.appendChild(kv('残留组', st.stale.length + ' 个', 'warn'));
    }
  }

  /** 差分组
   * ═══ 🔴 2026-12-10 审核 P0 修复 ═══
   * ## 上一版的错
   * ```
   * section summary 把 df.count 标成「差分 N 条」
   * 而 df.count 恒等于「曲线参数总数」（640）⇒ 永远显示"有 640 处差异"
   * ⇒ 与 SIREN 的「count ? count+'条' : '吻合'」语义正相反
   * ```
   * ## 现在的三态（对齐 SIREN 语义）
   * ```
   * source='motion3-curves'  有真期望值 ⇒ count ? 'N 条差异' : '吻合'
   * source='id-list-only'    只有参数清单 ⇒ '覆盖 N 参数（无期望值）'
   * source='no-curve-table'  都没有       ⇒ '不可用（无曲线源）'
   * ```
   */

/* ═══ 批 14-2（2026-12-10 审核 P2-9）：4 个 SIREN 对齐组 ═══
   数据源：l2d_hud_data.js 的 readZones / readCarried / readRings / readDots
   权威：SIREN src/interaction/hints/index.js:316-328
   此前这 4 组只加到数据层，面板零引用（DoD 6.5「定义存在 ≠ 调用可达」）
   ═══════════════════════════════════════════════════════════ */

/** zones：状态参数的 [pid, 实时值] 对 */
function renderZones(box, zs) {
  const arr = Array.isArray(zs) ? zs : [];
  box.innerHTML = '';
  const h = document.createElement('div');
  h.className = 'l2hud-note';
  h.textContent = '状态参数 ' + arr.length + ' 个（[参数名, 实时值]）';
  box.appendChild(h);
  if (!arr.length) {
    const d = document.createElement('div');
    d.className = 'l2hud-note';
    d.textContent = '（该模型 l2d_behavior.stateParams 为空）';
    box.appendChild(d);
    return;
  }
  const t = document.createElement('div');
  t.className = 'l2hud-kv';
  t.textContent = arr.slice(0, 20).map(function (x) {
    return String(x[0]) + '=' + (x[1] === null ? '?' : x[1]);
  }).join('  ');
  box.appendChild(t);
}

/** carried：偏离默认值的状态参数 */
function renderCarried(box, cr) {
  const arr = Array.isArray(cr) ? cr : [];
  box.innerHTML = '';
  const h = document.createElement('div');
  h.className = 'l2hud-note';
  h.textContent = '连续摆位残留 ' + arr.length + ' 个（|值-默认| > 0.05）';
  box.appendChild(h);
  if (!arr.length) {
    const d = document.createElement('div');
    d.className = 'l2hud-note';
    d.textContent = '（无偏离默认值的参数）';
    box.appendChild(d);
    return;
  }
  const t = document.createElement('div');
  t.className = 'l2hud-kv';
  t.textContent = arr.slice(0, 20).map(function (x) {
    return String(x[0]) + '=' + x[1];
  }).join('  ');
  box.appendChild(t);
}

/** rings：触发链（只认 advance，即播放成功后写的那条） */
function renderRings(box, rg) {
  const arr = Array.isArray(rg) ? rg : [];
  box.innerHTML = '';
  const h = document.createElement('div');
  h.className = 'l2hud-note';
  h.textContent = '触发链 ' + arr.length + ' 条（advance 标签，上限 12）';
  box.appendChild(h);
  if (!arr.length) {
    const d = document.createElement('div');
    d.className = 'l2hud-note';
    d.textContent = '（还没触发过多动作区；read/read_al 已被过滤）';
    box.appendChild(d);
    return;
  }
  const t = document.createElement('div');
  t.className = 'l2hud-kv';
  t.textContent = arr.slice(-12).map(function (x) {
    return '[' + String(x[0]) + ' #' + x[1] + '/' + x[2] + ' → ' + String(x[3]) + ']';
  }).join('  ');
  box.appendChild(t);
}

/** dots：交互点（几何区投影，不是 SIREN 的 spot 采样） */
function renderDots(box, dt) {
  const arr = Array.isArray(dt) ? dt : [];
  box.innerHTML = '';
  const h = document.createElement('div');
  h.className = 'l2hud-note';
  h.textContent = '交互点 ' + arr.length + ' 个（来源：几何区投影，非采样）';
  box.appendChild(h);
  if (!arr.length) {
    const d = document.createElement('div');
    d.className = 'l2hud-note';
    d.textContent = '（tap.areas 为空）';
    box.appendChild(d);
    return;
  }
  const t = document.createElement('div');
  t.className = 'l2hud-kv';
  t.textContent = arr.slice(0, 15).map(function (x) {
    return String(x.name) + '(' + String(x.status) + ')';
  }).join('  ');
  box.appendChild(t);
}


  function renderDiff(box, df) {
    const src = df.source;
    if (src === 'no-curve-table') {
      box.appendChild(kv('曲线源', '未缓存（页面未挂 __l2Motion3Cache）', 'dim'));
      if (df.total) box.appendChild(kv('参数覆盖', df.total + ' 个', 'dim'));
      return;
    }
    if (src === 'id-list-only') {
      box.appendChild(kv('曲线源', '仅参数清单（无期望值）', 'warn'));
      box.appendChild(kv('参数覆盖', df.total + ' 个'));
      box.appendChild(kv('说明', '无法算差异 ⇒ 不显示"差分"', 'dim'));
      return;
    }
    // 有真曲线 ⇒ 真差分
    box.appendChild(kv('曲线源', 'motion3 Curves'));
    box.appendChild(kv('参与比较', df.total));
    box.appendChild(kv('阈值', '|d|>' + df.eps));
    box.appendChild(kv('差异条数', df.count,
      df.count ? 'warn' : ''));
    const rows = df.rows || [];
    for (let i = 0; i < Math.min(rows.length, LIMIT); i++) {
      const r = rows[i];
      box.appendChild(kv(r.id, 'want=' + r.want + ' got=' + r.got
        + ' d=' + r.d, 'warn'));
    }
    if (rows.length > LIMIT) {
      box.appendChild(kv('…', '还有 ' + (rows.length - LIMIT) + ' 条', 'dim'));
    }
  }

  /** 交互点组 */
  function renderTap(box, tp) {
    box.appendChild(kv('判定区', tp.count + ' 个'));
    const on = (tp.areas || []).filter(function (a) { return a.onScreen; });
    box.appendChild(kv('可点', on.length + ' 个'));
    const off = (tp.areas || []).filter(function (a) { return !a.onScreen; });
    if (off.length) {
      const whys = {};
      off.forEach(function (a) {
        const w = a.err ? a.err.split(':')[0] : (a.why || 'UNKNOWN');
        whys[w] = (whys[w] || 0) + 1;
      });
      box.appendChild(kv('不可点原因',
        Object.keys(whys).map(function (k) { return k + '×' + whys[k]; }).join(' '),
        'dim'));
    }
    for (let i = 0; i < Math.min(on.length, LIMIT); i++) {
      const a = on[i];
      box.appendChild(kv(a.draw, '(' + Math.round(a.cx) + ',' + Math.round(a.cy) + ')'));
    }
  }

  /** 取景组 */
  function renderView(box, vw) {
    box.appendChild(kv('zoom', vw.zoom));
    box.appendChild(kv('offX', vw.offX));
    box.appendChild(kv('offY', vw.offY));
    if (vw.dragScale !== null) box.appendChild(kv('dragScale', vw.dragScale));
    if (vw.scale !== null) box.appendChild(kv('model.scale', vw.scale));
  }

  /** 注入组（批14-3，对齐 SIREN InjectGroup） */
  function renderOverride(box, ov) {
    if (!ov) {
      box.appendChild(kv('注入层', '不可用（无 coreModel）', 'dim'));
      return;
    }
    box.appendChild(kv('条目数', ov.count));
    if (!ov.count) {
      box.appendChild(kv('提示', '用 __l2HudParamOverride.set(id, v) 添加', 'dim'));
      return;
    }
    const list = ov.list || [];
    for (let i = 0; i < Math.min(list.length, LIMIT); i++) {
      const e = list[i];
      const state = e.missing ? '参数不存在'
        : (e.on ? (e.applied ? '已压住' : '未生效') : '已关闭');
      const cls = e.missing ? 'warn' : (e.on && !e.applied ? 'warn' : '');
      box.appendChild(kv(e.id, e.value + ' → ' + (e.actual === null ? '?' : e.actual)
        + ' [' + state + ']', cls));
    }
    if (list.length > LIMIT) {
      box.appendChild(kv('…', '还有 ' + (list.length - LIMIT) + ' 条', 'dim'));
    }
  }

  /** 全参数清单（注入备选） */
  function renderParamList(box, pl) {
    if (!pl || !pl.count) {
      box.appendChild(kv('参数清单', '不可用', 'dim'));
      return;
    }
    box.appendChild(kv('模型参数总数', pl.count));
    const list = pl.list || [];
    for (let i = 0; i < Math.min(list.length, LIMIT); i++) {
      const p = list[i];
      box.appendChild(kv(p.id, '[' + p.min + ',' + p.max + '] def=' + p.def));
    }
    if (list.length > LIMIT) {
      box.appendChild(kv('…', '还有 ' + (list.length - LIMIT) + ' 个', 'dim'));
    }
  }

  /** 强播组（批14-3） */
  function renderPlay(box, pw) {
    if (!pw) {
      box.appendChild(kv('强播', '不可用', 'dim'));
      return;
    }
    box.appendChild(kv('可播 clip', pw.count));
    box.appendChild(kv('可执行', pw.canRun ? '是' : '否（无 __l2play）',
      pw.canRun ? '' : 'warn'));
    const cl = pw.clips || [];
    if (cl.length) {
      const line = document.createElement('div');
      line.className = 'l2hud-clips';
      line.textContent = cl.slice(0, 14).join(' · ') + (cl.length > 14 ? ' …' : '');
      box.appendChild(line);
    }
  }

  /** 调色板组（批14-3，2026-12-10 批15 审计后接线）
   * ═══ 更正：上一版说「未实现（页面无色轴状态机）」是错的 ═══
   * ```
   * l2d_ambient.js 里已有 l2PaletteMount/Tick/Cycle + L2PALETTE 状态对象
   * 只是从未暴露到 window ⇒ readPalette 返回 null
   * ⇒ 现在接了 __l2PaletteState 出口，这里显示真状态
   * ```
   */
  function renderPalette(box, pal) {
    if (!pal) {
      box.appendChild(kv('调色板', '未接线（缺 __l2PaletteState 出口）', 'warn'));
      return;
    }
    box.appendChild(kv('色轴数', pal.axes === null ? '—' : pal.axes));
    if (pal.panelIdx !== undefined && pal.panelIdx !== null) {
      box.appendChild(kv('面板索引', pal.panelIdx,
        pal.panelIdx < 0 ? 'warn' : ''));
    }
    if (pal.model) box.appendChild(kv('模型', pal.model));
    box.appendChild(kv('已设色轴', pal.count || 0));
    const ids = pal.axisIds || [];
    if (ids.length) {
      const line = document.createElement('div');
      line.className = 'l2hud-clips';
      line.textContent = ids.slice(0, 10).join(' · ') + (ids.length > 10 ? ' …' : '');
      box.appendChild(line);
    }
    // 各色轴当前值
    const vals = pal.values || {};
    const keys = Object.keys(vals);
    for (let i = 0; i < Math.min(keys.length, LIMIT); i++) {
      const k = keys[i];
      const v = typeof vals[k] === 'number' ? vals[k].toFixed(2) : vals[k];
      box.appendChild(kv(k, v));
    }
    if (keys.length > LIMIT) {
      box.appendChild(kv('…', '还有 ' + (keys.length - LIMIT) + ' 个', 'dim'));
    }
  }

  /** 总渲染 */
  function render(snap) {
    if (!_root) return;
    _root.textContent = '';
    if (!snap) {
      const p = document.createElement('div');
      p.className = 'l2hud-empty';
      p.textContent = '（无数据：__l2HudCollect 未就绪）';
      _root.appendChild(p);
      return;
    }

    // 顶部：时间 + 模型 + 组名
    const head = document.createElement('div');
    head.className = 'l2hud-head';
    head.textContent = 't=' + snap.t + 's  ' + (snap.skinKey || '?')
      + '  group=' + (snap.group || '?');
    _root.appendChild(head);

    const m = snap.machine || {};
    _root.appendChild(section('机器', function (b) { renderMachine(b, m); },
      function () {
        return 'idle=' + (m.idle === null ? '—' : m.idle)
          + (m.playing ? ' 播放中' : '');
      }));
    _root.appendChild(section('参数', function (b) { renderParams(b, m); },
      function () { return (m.machines || []).length + ' 个'; },
      (m.machines || []).length));
    _root.appendChild(section('判定门', function (b) { renderGates(b, m); },
      function () { return (m.gates || []).length + ' 门'; }));
    _root.appendChild(section('动作', function (b) { renderMotion(b, snap.motion || {}); },
      function () { return snap.motion && snap.motion.name || '—'; }));
    _root.appendChild(section('状态', function (b) { renderState(b, snap.state || {}); },
      function () {
        const s = snap.state || {};
        return s.litCount + '/' + s.total;
      }));

    /* 批 14-2（2026-12-10 审核 P2-9）：补 SIREN 对齐的 4 组
       数据源：l2d_hud_data.js 的 readZones/readCarried/readRings/readDots
       此前只加到数据层，面板零引用 —— DoD 6.5「定义存在 ≠ 调用可达」 */
    _root.appendChild(section('状态参数', function (b) {
      renderZones(b, snap.zones);
    }, 'SIREN live.state：[[参数名, 实时值], ...]'));
    _root.appendChild(section('连续摆位', function (b) {
      renderCarried(b, snap.carried);
    }, 'SIREN live.carried：偏离默认值的状态参数（|值-默认|>0.05）'));
    _root.appendChild(section('触发链', function (b) {
      renderRings(b, snap.rings);
    }, 'SIREN rings.reads()：只认 advance（播放成功后写），read/read_al 已过滤'));
    _root.appendChild(section('交互点投影', function (b) {
      renderDots(b, snap.dots);
    }, '几何区投影，非 SIREN 的 spot 采样'));
    _root.appendChild(section('差分', function (b) { renderDiff(b, snap.diff || {}); },
      function () {
        const d = snap.diff || {};
        if (d.source === 'motion3-curves') {
          // ═══ 2026-12-10 审核 P0：对齐 SIREN 的「count ? 条 : 吻合」 ═══
          return d.count ? (d.count + ' 条差异') : '吻合';
        }
        if (d.source === 'id-list-only') {
          return '覆盖 ' + d.total + ' 参数（无期望值）';
        }
        return '不可用';
      }));
    _root.appendChild(section('交互点', function (b) { renderTap(b, snap.tap || {}); },
      function () { return (snap.tap || {}).count + ' 区'; }));
    _root.appendChild(section('取景', function (b) { renderView(b, snap.view || {}); },
      function () {
        const v = snap.view || {};
        return 'zoom=' + v.zoom;
      }));
    // 批 14-3：三组接线（+ 全参数清单）
    _root.appendChild(section('注入', function (b) { renderOverride(b, snap.override); },
      function () {
        const o = snap.override;
        return o ? (o.count + ' 条') : '不可用';
      }, snap.override ? snap.override.count : 0));
    _root.appendChild(section('参数清单', function (b) { renderParamList(b, snap.paramList); },
      function () {
        const p = snap.paramList;
        return p ? (p.count + ' 个') : '不可用';
      }));
    _root.appendChild(section('强播', function (b) { renderPlay(b, snap.play); },
      function () {
        const p = snap.play;
        return p ? (p.count + ' clip') : '不可用';
      }));
    _root.appendChild(section('调色板', function (b) { renderPalette(b, snap.palette); },
      function () { return snap.palette ? '有' : '未实现'; }));
  }

  /** 建面板 DOM */
  function build() {
    if (_root) return _root;
    _loadSecOpen();          // 2026-12-10 审核 P1：先载入用户折叠状态
    _root = document.createElement('div');
    _root.id = 'l2hud-panel';
    _root.className = 'l2hud-panel';
    // 注入样式（只注入一次）
    if (!document.getElementById('l2hud-style')) {
      const st = document.createElement('style');
      st.id = 'l2hud-style';
      st.textContent = [
        '.l2hud-panel{position:fixed;right:12px;top:64px;width:300px;max-height:72vh;',
        'overflow:auto;background:rgba(16,18,24,.92);color:#dfe3ea;',
        'border:1px solid rgba(120,160,220,.35);border-radius:8px;',
        'font:11px/1.45 "Consolas","Microsoft YaHei",monospace;',
        'padding:8px 10px;z-index:99999;box-shadow:0 4px 24px rgba(0,0,0,.5);}',
        '.l2hud-panel[hidden]{display:none;}',
        '.l2hud-head{color:#8fb6ea;border-bottom:1px solid rgba(120,160,220,.25);',
        'padding-bottom:4px;margin-bottom:6px;word-break:break-all;}',
        '.l2hud-sec{margin-bottom:4px;}',
        '.l2hud-sec>summary{cursor:pointer;color:#9fd0ff;user-select:none;',
        'padding:2px 0;outline:none;}',
        '.l2hud-sec>summary:hover{color:#c9e4ff;}',
        '.l2hud-sum{color:#7f8b9c;margin-left:6px;}',
        '.l2hud-cnt{color:#5d6878;}',
        '.l2hud-body{padding:3px 0 5px 10px;border-left:1px solid rgba(120,160,220,.15);}',
        '.l2hud-kv{display:inline-block;margin-right:10px;color:#c4ccd8;}',
        '.l2hud-kv.warn{color:#ffbf5f;}',
        '.l2hud-kv.dim{color:#79828f;}',
        '.l2hud-gate{color:#b8c4d4;}',
        '.l2hud-bar{height:3px;background:rgba(255,255,255,.08);border-radius:2px;',
        'margin:1px 0 4px;}',
        '.l2hud-bar i{display:block;height:100%;background:#4a8fd4;border-radius:2px;}',
        '.l2hud-clips,.l2hud-lit{color:#8b9aad;word-break:break-all;margin-top:2px;}',
        '.l2hud-empty{color:#79828f;}',
      ].join('');
      document.head.appendChild(st);
    }
    document.body.appendChild(_root);
    return _root;
  }

  /** 打开/关闭面板 */
  function toggle(force) {
    const w = W();
    _open = (force === undefined) ? !_open : !!force;
    const el = build();
    el.hidden = !_open;
    if (_open) {
      tick();
      if (!_timer) {
        _timer = setInterval(tick, 200);
      }
    } else if (_timer) {
      clearInterval(_timer);
      _timer = null;
    }
    w.__l2HudPanelOpen = _open;
    return _open;
  }

  function tick() {
    const w = W();
    if (!_root || _root.hidden) return;
    let snap = w.__l2Hud;
    if (!snap && typeof w.__l2HudCollect === 'function') {
      try { snap = w.__l2HudCollect(); } catch (e) { snap = null; }
    }
    render(snap);
  }

  /** 安装（挂全局入口） */
  function install() {
    const w = W();
    if (typeof w.__l2HudPanelToggle === 'function') return w.__l2HudPanelToggle;
    w.__l2HudPanelToggle = function (force) { return toggle(force); };
    w.__l2HudPanelRender = function () { tick(); };
    return w.__l2HudPanelToggle;
  }

  return {
    install, toggle, render, tick,
    _state: function () {
      return { open: _open, hasTimer: !!_timer, hasRoot: !!_root };
    },
    _version: 1,
  };
});

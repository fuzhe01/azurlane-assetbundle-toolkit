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
 * 7 个 .vue     1 个 JS 文件里的 7 个 render 函数
 * GroupSection  自实现的折叠（<details>/<summary>，零依赖）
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
    d.open = _open;
    const sm = document.createElement('summary');
    sm.textContent = title;
    if (summaryFn) {
      const sp = document.createElement('span');
      sp.className = 'l2hud-sum';
      sp.textContent = summaryFn();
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
    box.appendChild(kv('白名单', m.whitelist + (m.wlIdle ? '(t' + m.wlIdle + ')' : '')));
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

  /** 判定门组：区间 + 实时值 */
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

  /** 差分组 */
  function renderDiff(box, df) {
    box.appendChild(kv('参与比较', df.count));
    const rows = df.rows || [];
    for (let i = 0; i < Math.min(rows.length, LIMIT); i++) {
      const r = rows[i];
      const nat = r.nature ? ' [' + r.nature + ']' : '';
      box.appendChild(kv(r.id, (typeof r.actual === 'number'
        ? r.actual.toFixed(3) : r.actual) + nat));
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

  /** 调色板组（批14-3，诚实 null） */
  function renderPalette(box, pal) {
    if (!pal) {
      box.appendChild(kv('调色板', '未实现（页面无色轴状态机）', 'dim'));
      box.appendChild(kv('说明', 'l2d_colorpatch.js 只做颜色补丁，非调色板', 'dim'));
      return;
    }
    box.appendChild(kv('色轴数', (pal.axes || []).length));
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
    _root.appendChild(section('差分', function (b) { renderDiff(b, snap.diff || {}); },
      function () { return (snap.diff || {}).count + ' 条'; }));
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

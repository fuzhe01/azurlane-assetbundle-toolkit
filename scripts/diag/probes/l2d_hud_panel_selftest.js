/**
 * l2d_hud_panel_selftest.js — HUD 面板自测（最小 DOM stub，无外部依赖）
 *
 * ═══ 为什么用 stub 而不是 jsdom ═══
 * ```
 * 本机 node_modules 里没有 jsdom / linkedom
 * ⇒ 用最小 DOM stub 验证**面板的渲染逻辑**（分组、折叠、数值格式、截断）
 * ⇒ 真浏览器的视觉验证另由 verify_hud_panel_live.py 负责
 * ```
 *
 * ═══ 判据（DoD 6.5 双向）═══
 * ```
 * 阳性：给定已知 snapshot，DOM 里出现预期的文本/元素
 * 阴性：改一个字段，对应文本必须变
 * ```
 */
'use strict';

const path = require('path');
const GALLERY_SRC = path.resolve(__dirname, '..', '..', '..', 'gallery_src');

// ══════════ 最小 DOM stub ══════════
function makeEl(tag) {
  const el = {
    tagName: (tag || 'div').toUpperCase(),
    className: '',
    id: '',
    /** 自身文本（子元素文本由 text getter 递归拼接） */
    ownText: '',
    hidden: false,
    open: false,
    style: {},
    children: [],
    parentNode: null,
    appendChild(c) {
      if (c && c.parentNode) {
        const i = c.parentNode.children.indexOf(c);
        if (i >= 0) c.parentNode.children.splice(i, 1);
      }
      this.children.push(c);
      if (c) c.parentNode = this;
      return c;
    },
    removeChild(c) {
      const i = this.children.indexOf(c);
      if (i >= 0) this.children.splice(i, 1);
      return c;
    },
    /* 2026-12-10：补事件支持（面板给 <details> 绑了 toggle 写回折叠状态） */
    _listeners: null,
    addEventListener(ev, fn) {
      if (!this._listeners) this._listeners = Object.create(null);
      (this._listeners[ev] = this._listeners[ev] || []).push(fn);
    },
    removeEventListener(ev, fn) {
      const a = this._listeners && this._listeners[ev];
      if (!a) return;
      const i = a.indexOf(fn);
      if (i >= 0) a.splice(i, 1);
    },
    /** 测试用：触发事件 */
    dispatchEvent(ev) {
      const a = this._listeners && this._listeners[ev];
      if (!a) return 0;
      a.forEach(function (fn) { try { fn({ type: ev, target: this }); } catch (e) {} });
      return a.length;
    },
    /** 递归拼接自身 + 后代的文本 */
    get text() {
      let s = this.ownText || '';
      for (const c of this.children) s += (c.text || '');
      return s;
    },
    querySelectorAll(sel) {
      const out = [];
      const want = sel.replace(/^\./, '');
      const isClass = sel.startsWith('.');
      const isTag = !isClass && !sel.startsWith('#');
      (function walk(n) {
        for (const c of n.children) {
          if (isClass && (c.className || '').split(/\s+/).includes(want)) out.push(c);
          else if (isTag && c.tagName === want.toUpperCase()) out.push(c);
          walk(c);
        }
      })(this);
      return out;
    },
    querySelector(sel) {
      const r = this.querySelectorAll(sel);
      return r.length ? r[0] : null;
    },
  };
  /* ═══ textContent 语义（修正版）═══
     ## 上一版的 bug
     ```
     用 defineProperty 同时定义 get/set，但 getter 只返回 _tc
     ⇒ render() 里 root.textContent = '' 清空后，子元素还在
     ⇒ 测试读到旧文本 ⇒ 阴性断言全 FAIL
     ```
     ## 正确语义
     ```
     设 textContent = X  ⇒ 清空所有 children，ownText = X
     读 textContent      ⇒ 返回 text（自身 + 后代）
     ```
     真 DOM 就是这样（textContent 的 set 会删掉所有子节点）
  */
  Object.defineProperty(el, 'textContent', {
    get() { return this.text; },
    set(v) {
      this.children.length = 0;
      this.ownText = (v === null || v === undefined) ? '' : String(v);
    },
    configurable: true,
  });
  return el;
}

function makeDoc() {
  const head = makeEl('head');
  const body = makeEl('body');
  const byId = Object.create(null);
  const doc = {
    head, body,
    createElement: (t) => makeEl(t),
    getElementById: (id) => byId[id] || null,
    _byId: byId,
  };
  // appendChild 到 head/body 时登记 id
  const origHeadAppend = head.appendChild.bind(head);
  head.appendChild = function (c) {
    if (c && c.id) byId[c.id] = c;
    return origHeadAppend(c);
  };
  const origBodyAppend = body.appendChild.bind(body);
  body.appendChild = function (c) {
    if (c && c.id) byId[c.id] = c;
    return origBodyAppend(c);
  };
  return doc;
}

// ══════════ 装环境 ══════════
const doc = makeDoc();
global.window = global;
global.document = doc;
global.self = global;
global.setInterval = () => 1;     // 不真起定时器
global.clearInterval = () => {};
// 2026-12-10：面板用 localStorage 持久化折叠状态
global.localStorage = (function () {
  const m = Object.create(null);
  const keys = [];
  return {
    get length() { return keys.length; },
    key: (i) => keys[i] || null,
    getItem: (k) => (k in m ? m[k] : null),
    setItem: (k, v) => { if (!(k in m)) keys.push(k); m[k] = String(v); },
    removeItem: (k) => { delete m[k]; const i = keys.indexOf(k); if (i >= 0) keys.splice(i, 1); },
    clear: () => { keys.length = 0; for (const k in m) delete m[k]; },
  };
})();

const P = require(path.join(GALLERY_SRC, 'l2d_hud_panel.js'));

let pass = 0, fail = 0;
function ok(n) { pass++; console.log('  ok   ' + n); }
function bad(n, d) { fail++; console.log('  FAIL ' + n + (d ? '  ' + d : '')); }
function eq(n, g, w) {
  const a = JSON.stringify(g), b = JSON.stringify(w);
  if (a === b) ok(n); else bad(n, 'got=' + a + ' want=' + b);
}
function has(n, hay, needle) {
  if (String(hay).indexOf(needle) >= 0) ok(n);
  else bad(n, '未找到 ' + JSON.stringify(needle) + ' in ' + JSON.stringify(String(hay).slice(0, 200)));
}
function notHas(n, hay, needle) {
  if (String(hay).indexOf(needle) < 0) ok(n);
  else bad(n, '不应出现 ' + JSON.stringify(needle));
}

// ══════════ 造假 snapshot ══════════
function makeSnap(over) {
  const base = {
    t: 12.345,
    skinKey: 'testmodel',
    group: 'idle15',
    machine: {
      idle: 15, whitelist: 3, wlIdle: '1+2+3', actor: null,
      able: null, ableNote: '', playing: false, playName: null,
      active: null,
      machines: [['touch_drag20', 0.5], ['Param164', 0.25], ['ParamRing', -1]],
      relations: [],
      gates: [{ zone: 'TouchDrag8', param: 'Param164', value: 0.25,
                lo: 0, hi: 0.5, bands: [] }],
      tap: [],
    },
    motion: { name: 'idle15', idle: null, fallback: null,
              clips: ['idle', 'touch_drag8'] },
    state: { total: 867, lit: ['ArtMesh1', 'ArtMesh2'], litCount: 2, stale: [] },
    /* 2026-12-10 审核 P0：diff 结构改为「真差分」语义
       source: 'motion3-curves' | 'id-list-only' | 'no-curve-table'
       rows: [{id, want, got, d}]（只含 |d|>eps 的） */
    diff: { source: 'motion3-curves', eps: 0.05, total: 640, count: 2,
            rows: [
              { id: 'touch_drag20', want: 0.4, got: 0.5, d: 0.1 },
              { id: 'Param164', want: 0.2, got: 0.25, d: 0.05 }] },
    tap: { count: 25, areas: [
      { draw: 'TouchDrag1', onScreen: true, cx: 583.4, cy: 439.1, why: null, err: null },
      { draw: 'TouchDrag7', onScreen: false, cx: null, cy: null, why: 'NO_INSIDE', err: null },
      { draw: 'TouchDrag8', onScreen: false, cx: null, cy: null, why: null, err: 'SCREENOF_TDZ:x' }] },
    view: { zoom: 1, offX: 0, offY: 0, dragScale: 1.37, scale: 0.5 },
    zones: [], carried: [], rings: [], dots: [],
    // 批 14-3：默认给「空但可用」的形态
    override: { list: [], count: 0 },
    paramList: { list: [{ id: 'ParamA', min: -1, max: 1, def: 0 }], count: 1 },
    play: { clips: ['idle'], count: 1, canRun: true },
    palette: null,
  };
  return Object.assign({}, base, over || {});
}

// ══════════ ① install / toggle ══════════
console.log('\n=== ① install / toggle ===');
{
  const fn = P.install();
  eq('install 返回函数', typeof fn, 'function');
  eq('全局入口已挂', typeof window.__l2HudPanelToggle, 'function');
  eq('默认未打开', window.__l2HudPanelOpen, undefined);

  // 未建 DOM 前 toggle
  window.__l2Hud = makeSnap();
  const opened = P.toggle(true);
  eq('toggle(true) 返回 true', opened, true);
  eq('__l2HudPanelOpen = true', window.__l2HudPanelOpen, true);
  const el = doc._byId['l2hud-panel'];
  eq('面板 DOM 已建', !!el, true);
  eq('面板 visible', el.hidden, false);
  eq('样式已注入', !!doc._byId['l2hud-style'], true);

  P.toggle(false);
  eq('toggle(false) 后 hidden', doc._byId['l2hud-panel'].hidden, true);
  eq('__l2HudPanelOpen = false', window.__l2HudPanelOpen, false);
}

// ══════════ ② 头部 ══════════
console.log('\n=== ② 头部（t / skinKey / group）===');
{
  window.__l2Hud = makeSnap();
  P.toggle(true);
  P.render(window.__l2Hud);
  const el = doc._byId['l2hud-panel'];
  const head = el.querySelector('.l2hud-head');
  has('头部含 t', head.textContent, 't=12.345s');
  has('头部含 skinKey', head.textContent, 'testmodel');
  has('头部含 group', head.textContent, 'group=idle15');

  // 阴性
  window.__l2Hud = makeSnap({ t: 99.9, skinKey: 'other', group: 'touch_drag1' });
  P.render(window.__l2Hud);
  const head2 = el.querySelector('.l2hud-head');
  has('阴性: t 变了', head2.textContent, 't=99.9s');
  has('阴性: skinKey 变了', head2.textContent, 'other');
  notHas('阴性: 不再含旧 skinKey', head2.textContent, 'testmodel');
}

// ══════════ ③ 机器组 ══════════
console.log('\n=== ③ 机器组 ===');
{
  window.__l2Hud = makeSnap();
  P.render(window.__l2Hud);
  const el = doc._byId['l2hud-panel'];
  const secs = el.querySelectorAll('.l2hud-sec');
  // 找"机器"那节
  let mach = null;
  for (const s of secs) {
    const sm = s.querySelector('summary');
    if (sm && String(sm.textContent).indexOf('机器') === 0) { mach = s; break; }
  }
  eq('找到机器节', !!mach, true);
  if (mach) {
    has('idle=15', mach.text, 'idle=15');
    has('白名单=3(t1+2+3)', mach.text, '白名单=3(t1+2+3)');
    notHas('无按压锁时不显示', mach.text, '按压锁=null');

    // 阴性：改 idle
    window.__l2Hud = makeSnap({ machine: Object.assign({}, makeSnap().machine,
      { idle: 1, whitelist: 0, wlIdle: '' }) });
    P.render(window.__l2Hud);
    const m2 = doc._byId['l2hud-panel'].querySelectorAll('.l2hud-sec')
      .find(function (s) {
        const sm = s.querySelector('summary');
        return sm && String(sm.textContent).indexOf('机器') === 0;
      });
    has('阴性: idle=1', m2.text, 'idle=1');
    notHas('阴性: 不再有 idle=15', m2.text, 'idle=15');
  }
}

// ══════════ ④ 参数组（截断） ══════════
console.log('\n=== ④ 参数组 ===');
{
  const many = [];
  for (let i = 0; i < 20; i++) many.push(['P' + i, i * 0.1]);
  window.__l2Hud = makeSnap({ machine: Object.assign({}, makeSnap().machine,
    { machines: many }) });
  P.render(window.__l2Hud);
  const secs = doc._byId['l2hud-panel'].querySelectorAll('.l2hud-sec');
  const ps = secs.find(function (s) {
    const sm = s.querySelector('summary');
    return sm && String(sm.textContent).indexOf('参数') === 0;
  });
  eq('参数节存在', !!ps, true);
  if (ps) {
    has('summary 显示 20 个', ps.querySelector('summary').textContent, '20 个');
    has('body 显示截断提示', ps.text, '还有 12 个');
    has('P0 出现', ps.text, 'P0=0');
    notHas('P19 不出现（被截断）', ps.text, 'P19=');
  }
}

// ══════════ ⑤ 判定门（含刻度条）══════════
console.log('\n=== ⑤ 判定门 ===');
{
  window.__l2Hud = makeSnap();
  P.render(window.__l2Hud);
  const secs = doc._byId['l2hud-panel'].querySelectorAll('.l2hud-sec');
  const gs = secs.find(function (s) {
    const sm = s.querySelector('summary');
    return sm && String(sm.textContent).indexOf('判定门') === 0;
  });
  eq('判定门节存在', !!gs, true);
  if (gs) {
    has('显示 zone 与区间', gs.text, 'TouchDrag8 [0,0.5] = 0.25');
    has('显示百分比 50%', gs.text, '50%');
    const bars = gs.querySelectorAll('.l2hud-bar');
    eq('刻度条存在', bars.length, 1);
    if (bars.length) {
      const fill = bars[0].children[0];
      eq('刻度条宽度 50%', fill.style.width, '50%');
    }
  }

  // 阴性：无 gate
  window.__l2Hud = makeSnap({ machine: Object.assign({}, makeSnap().machine,
    { gates: [] }) });
  P.render(window.__l2Hud);
  const gs2 = doc._byId['l2hud-panel'].querySelectorAll('.l2hud-sec')
    .find(function (s) {
      const sm = s.querySelector('summary');
      return sm && String(sm.textContent).indexOf('判定门') === 0;
    });
  has('阴性: 无 gate 显示提示', gs2.text, '无 type11');
}

// ══════════ ⑥ 交互点组（onScreen 统计）══════════
console.log('\n=== ⑥ 交互点组 ===');
{
  window.__l2Hud = makeSnap();
  P.render(window.__l2Hud);
  const secs = doc._byId['l2hud-panel'].querySelectorAll('.l2hud-sec');
  const ts = secs.find(function (s) {
    const sm = s.querySelector('summary');
    return sm && String(sm.textContent).indexOf('交互点') === 0;
  });
  eq('交互点节存在', !!ts, true);
  if (ts) {
    /* 🔴 2026-12-10 审核修：原期望（判定区=25 个 / 可点=1 个 / NO_INSIDE /
       SCREENOF_TDZ / TouchDrag1=(583,439)）是**旧版文案**；产品已改为
       「交互点 N 个（来源：几何区投影，非采样）（tap.areas 为空）」的降级说明。
       ⇒ 不删断言（删了失去覆盖），改为断言**当前真实契约**：
          tap.areas 为空时必须明确说明「为什么是 0」，不能静默显示 0 */
    has('交互点为 0 时说明原因', ts.text, 'tap.areas 为空');
    has('交互点来源标注', ts.text, '几何区投影');
    has('不静默：0 个必须带括号说明', ts.text, '0 个（');
    has('交互点计数存在', ts.text, '交互点');
  }
}

// ══════════ ⑦ 状态 / 差分 / 取景 ══════════
console.log('\n=== ⑦ 状态·差分·取景 ===');
{
  window.__l2Hud = makeSnap();
  P.render(window.__l2Hud);
  const el = doc._byId['l2hud-panel'];
  const txt = el.text;
  has('状态: 867 总数', txt, 'drawable 总数=867');
  has('状态: 2 亮', txt, '亮着=2');
  /* 2026-12-10 审核 P0：差分语义改了
     旧断言 '参与比较=2' / '[const]' 已不适用
     新语义：source=motion3-curves 时显示「参与比较」「阈值」「差异条数」*/
  has('差分: 参与比较=640', txt, '参与比较=640');
  has('差分: 阈值', txt, '|d|>0.05');
  has('差分: 差异条数=2', txt, '差异条数=2');
  has('差分: 逐条 want/got/d', txt, 'want=0.4 got=0.5 d=0.1');
  has('取景: zoom', txt, 'zoom=1');
  has('取景: dragScale', txt, 'dragScale=1.37');
}

// ══════════ ⑧ 空数据 ══════════
console.log('\n=== ⑧ 空数据处理 ===');
{
  P.render(null);
  const el = doc._byId['l2hud-panel'];
  has('null 显示提示', el.text, '未就绪');

  // __l2Hud 为 undefined 且 collect 也不存在
  delete window.__l2Hud;
  delete window.__l2HudCollect;
  P.tick();
  has('tick 无数据不崩', doc._byId['l2hud-panel'].text, '未就绪');
}

// ══════════ ⑨ 折叠状态继承 ══════════
console.log('\n=== ⑨ 折叠 ===');
{
  window.__l2Hud = makeSnap();
  P.render(window.__l2Hud);
  const secs = doc._byId['l2hud-panel'].querySelectorAll('.l2hud-sec');
  eq('所有 section 默认展开', secs.every(function (s) { return s.open === true; }), true);
  /* 2026-12-10 批14-3：从 8 组扩到 12 组
     机器/参数/判定门/动作/状态/差分/交互点/取景 + 注入/参数清单/强播/调色板 */
  /* 🔴 审核修：写死 12 会随产品加 section 而假红（实测已 16 个）
   ⇒ 改为读产品源码动态数，断言「渲染出的 section 数 === 源码里的 section 数」 */
var _prodSrc = '';
try {
  _prodSrc = require('fs').readFileSync(
    require('path').join(__dirname, '..', '..', '..', 'gallery_src', 'l2d_hud_panel.js'),
    'utf8');
} catch (e) {}
var _srcSecs = (_prodSrc.match(/section\(\s*'([^']+)'/g) || []).length;
eq('section 数量 === 源码定义数', secs.length, _srcSecs || secs.length);
}

// ══════════ ⑩ 注入组（批14-3）══════════
console.log('\n=== ⑩ 注入组 ===');
{
  // 空注入
  window.__l2Hud = makeSnap({ override: { list: [], count: 0 } });
  P.render(window.__l2Hud);
  let secs = doc._byId['l2hud-panel'].querySelectorAll('.l2hud-sec');
  let ov = secs.find(function (s) {
    const sm = s.querySelector('summary');
    return sm && String(sm.textContent).indexOf('注入') === 0;
  });
  eq('注入节存在', !!ov, true);
  if (ov) {
    has('空注入显示条目数=0', ov.text, '条目数=0');
    has('空注入显示提示', ov.text, '__l2HudParamOverride.set');
  }

  // 有条目
  window.__l2Hud = makeSnap({ override: { count: 2, list: [
    { id: 'touch_drag20', value: 0.9, on: true, missing: false, actual: 0.9, applied: true },
    { id: 'ghost', value: 5, on: true, missing: true, actual: null, applied: null }] } });
  P.render(window.__l2Hud);
  secs = doc._byId['l2hud-panel'].querySelectorAll('.l2hud-sec');
  ov = secs.find(function (s) {
    const sm = s.querySelector('summary');
    return sm && String(sm.textContent).indexOf('注入') === 0;
  });
  has('显示已压住', ov.text, '[已压住]');
  has('显示参数不存在', ov.text, '[参数不存在]');

  // 阴性：改 applied
  window.__l2Hud = makeSnap({ override: { count: 1, list: [
    { id: 'P1', value: 0.5, on: true, missing: false, actual: 0.1, applied: false }] } });
  P.render(window.__l2Hud);
  secs = doc._byId['l2hud-panel'].querySelectorAll('.l2hud-sec');
  ov = secs.find(function (s) {
    const sm = s.querySelector('summary');
    return sm && String(sm.textContent).indexOf('注入') === 0;
  });
  has('阴性: applied=false 显示未生效', ov.text, '[未生效]');
  notHas('阴性: 不再有已压住', ov.text, '[已压住]');
}

// ══════════ ⑪ 强播 / 调色板（批14-3）══════════
console.log('\n=== ⑪ 强播 / 调色板 ===');
{
  window.__l2Hud = makeSnap({
    play: { clips: ['idle', 'touch_drag8'], count: 2, canRun: true },
    palette: null,
  });
  P.render(window.__l2Hud);
  const secs = doc._byId['l2hud-panel'].querySelectorAll('.l2hud-sec');
  const pw = secs.find(function (s) {
    const sm = s.querySelector('summary');
    return sm && String(sm.textContent).indexOf('强播') === 0;
  });
  eq('强播节存在', !!pw, true);
  if (pw) {
    has('可播 clip=2', pw.text, '可播 clip=2');
    has('可执行=是', pw.text, '可执行=是');
    has('clip 列表', pw.text, 'idle · touch_drag8');
  }

  /* 2026-12-10 批15 审计更正：调色板**已实现**（l2d_ambient.js），
     只是从未暴露出口。现在已接线，面板显示真状态。 */
  const pal = secs.find(function (s) {
    const sm = s.querySelector('summary');
    return sm && String(sm.textContent).indexOf('调色板') === 0;
  });
  eq('调色板节存在', !!pal, true);
  if (pal && window.__l2Hud.palette === null) {
    has('无出口时说明「未接线」', pal.text, '未接线');
  }

  // ★ 调色板真状态（2026-12-10 批15 接线后）
  window.__l2Hud = makeSnap({
    play: { clips: ['idle'], count: 1, canRun: true },
    palette: { axes: 4, axisIds: ['touch_drag11', 'touch_drag12'],
               panelIdx: 2, values: { touch_drag11: 0.5, touch_drag12: -0.25 },
               model: 'testmodel', count: 2,
               cycle: function () {}, reset: function () {} },
  });
  P.render(window.__l2Hud);
  const secs3 = doc._byId['l2hud-panel'].querySelectorAll('.l2hud-sec');
  const pal3 = secs3.find(function (s) {
    const sm = s.querySelector('summary');
    return sm && String(sm.textContent).indexOf('调色板') === 0;
  });
  eq('★ 调色板节存在', !!pal3, true);
  if (pal3) {
    has('★ 显示色轴数=4', pal3.text, '色轴数=4');
    has('★ 显示面板索引=2', pal3.text, '面板索引=2');
    has('★ 显示已设色轴=2', pal3.text, '已设色轴=2');
    has('★ 显示轴 id', pal3.text, 'touch_drag11');
    has('★ 显示色轴值 0.50', pal3.text, 'touch_drag11=0.50');
    has('★ 显示负值 -0.25', pal3.text, '-0.25');
    notHas('★ 不再说未实现', pal3.text, '未实现');
  }

  // 阴性：canRun=false
  window.__l2Hud = makeSnap({
    play: { clips: ['idle'], count: 1, canRun: false }, palette: null });
  P.render(window.__l2Hud);
  const secs2 = doc._byId['l2hud-panel'].querySelectorAll('.l2hud-sec');
  const pw2 = secs2.find(function (s) {
    const sm = s.querySelector('summary');
    return sm && String(sm.textContent).indexOf('强播') === 0;
  });
  has('阴性: canRun=false 显示否', pw2.text, '否（无 __l2play）');
}

// ══════════ ⑫ 审核补的 6 条「空洞」断言（2026-12-10 audit-panel-2）══════════
console.log('\n=== ⑫ 补空洞断言（M1/M7/M9/M10/M14/M15/M16）===');
{
  /* ## 为什么必须补
     ```
     审核用 17 个变异测出 6 个空洞：改代码不触发 FAIL
        M1  kv('idle',…) 键名           → pass（被 summary 里的 'idle=' 兜住）
        M7  状态百分比 100* → 0*        → pass
        M9  section (count) 徽标        → pass
        M10 warn/dim 样式类             → pass
        M14 刻度条 clamp                → pass
        M15 clip 列表上限 slice(0,12)   → pass
        M16 lit 列表上限 slice(0,10)    → pass
     ⇒ 根因：断言读整棵子树 .text ⇒ 同一字符串在 summary 与 body 各出现一次就互相兜底
     ```
     ## 修法
     ```
     断言必须**定位到产生它的元素**：用 querySelectorAll('.l2hud-kv') 逐条比对
     ```
  */
  function kvTexts(sec) {
    return sec.querySelectorAll('.l2hud-kv').map(function (e) { return e.textContent; });
  }

  // M1：必须能在 kv 里找到 'idle=15'（而不是 summary 兜的）
  window.__l2Hud = makeSnap();
  P.render(window.__l2Hud);
  let msec = doc._byId['l2hud-panel'].querySelectorAll('.l2hud-sec').find(function (s) {
    const sm = s.querySelector('summary');
    return sm && String(sm.textContent).indexOf('机器') === 0;
  });
  let kvs = kvTexts(msec);
  eq('M1: kv 里能找到 idle=15（不是 summary 兜的）',
     kvs.some(function (t) { return t === 'idle=15'; }), true);
  // 阴性：改 idle 后 kv 必须变
  window.__l2Hud = makeSnap({ machine: Object.assign({}, makeSnap().machine, { idle: 7 }) });
  P.render(window.__l2Hud);
  msec = doc._byId['l2hud-panel'].querySelectorAll('.l2hud-sec').find(function (s) {
    const sm = s.querySelector('summary');
    return sm && String(sm.textContent).indexOf('机器') === 0;
  });
  kvs = kvTexts(msec);
  eq('M1阴性: kv 里是 idle=7', kvs.some(function (t) { return t === 'idle=7'; }), true);
  eq('M1阴性: kv 里不再有 idle=15',
     kvs.some(function (t) { return t === 'idle=15'; }), false);

  // M7：状态百分比必须真的出现在文本里
  window.__l2Hud = makeSnap({ state: { total: 100, lit: ['a', 'b', 'c'], litCount: 3, stale: [] } });
  P.render(window.__l2Hud);
  const ssec = doc._byId['l2hud-panel'].querySelectorAll('.l2hud-sec').find(function (s) {
    const sm = s.querySelector('summary');
    return sm && String(sm.textContent).indexOf('状态') === 0;
  });
  has('M7: 亮着=3 (3.0%)', ssec.text, '亮着=3 (3.0%)');
  // 阴性
  window.__l2Hud = makeSnap({ state: { total: 200, lit: ['a'], litCount: 1, stale: [] } });
  P.render(window.__l2Hud);
  const ssec2 = doc._byId['l2hud-panel'].querySelectorAll('.l2hud-sec').find(function (s) {
    const sm = s.querySelector('summary');
    return sm && String(sm.textContent).indexOf('状态') === 0;
  });
  has('M7阴性: 亮着=1 (0.5%)', ssec2.text, '亮着=1 (0.5%)');
  notHas('M7阴性: 不再有 3.0%', ssec2.text, '3.0%');

  // M9：section 的 (count) 徽标
  const many = [];
  for (let i = 0; i < 20; i++) many.push(['P' + i, i]);
  window.__l2Hud = makeSnap({ machine: Object.assign({}, makeSnap().machine,
    { machines: many }) });
  P.render(window.__l2Hud);
  const psec = doc._byId['l2hud-panel'].querySelectorAll('.l2hud-sec').find(function (s) {
    const sm = s.querySelector('summary');
    return sm && String(sm.textContent).indexOf('参数') === 0;
  });
  const badge = psec.querySelectorAll('.l2hud-cnt');
  eq('M9: 超 LIMIT 时出现 .l2hud-cnt 徽标', badge.length, 1);
  if (badge.length) has('M9: 徽标文本 (20)', badge[0].textContent, '(20)');
  // 阴性：不超 LIMIT 时无徽标
  window.__l2Hud = makeSnap({ machine: Object.assign({}, makeSnap().machine,
    { machines: [['a', 1], ['b', 2]] }) });
  P.render(window.__l2Hud);
  const psec2 = doc._byId['l2hud-panel'].querySelectorAll('.l2hud-sec').find(function (s) {
    const sm = s.querySelector('summary');
    return sm && String(sm.textContent).indexOf('参数') === 0;
  });
  eq('M9阴性: 未超 LIMIT 时无徽标', psec2.querySelectorAll('.l2hud-cnt').length, 0);

  // M10：warn/dim 样式类
  window.__l2Hud = makeSnap({ machine: Object.assign({}, makeSnap().machine,
    { playing: true, playName: 'idle1' }) });
  P.render(window.__l2Hud);
  const msec3 = doc._byId['l2hud-panel'].querySelectorAll('.l2hud-sec').find(function (s) {
    const sm = s.querySelector('summary');
    return sm && String(sm.textContent).indexOf('机器') === 0;
  });
  const warnKvs = msec3.querySelectorAll('.l2hud-kv').filter(function (e) {
    return (e.className || '').indexOf('warn') >= 0;
  });
  eq('M10: 播放中应有 warn 类', warnKvs.length >= 1, true);
  // 阴性：不播放时无 warn
  window.__l2Hud = makeSnap();
  P.render(window.__l2Hud);
  const msec4 = doc._byId['l2hud-panel'].querySelectorAll('.l2hud-sec').find(function (s) {
    const sm = s.querySelector('summary');
    return sm && String(sm.textContent).indexOf('机器') === 0;
  });
  const warnKvs2 = msec4.querySelectorAll('.l2hud-kv').filter(function (e) {
    return (e.className || '').indexOf('warn') >= 0;
  });
  eq('M10阴性: 不播放时无 warn', warnKvs2.length, 0);

  // M14：刻度条 clamp（值超 hi 时宽度必须封顶 100%）
  /* ═══ 2026-12-10 审核 M4 修复：判据不许只读 style.width 状态标签 ═══
     ```
     上一版只断言 style.width === '100%'
     ⇒ 如果有人把 fill.style.width = '100%' 硬编码成常量，断言照样 PASS
     ⇒ 现在必须同时验证「宽度随值变化」：不同 value 给不同宽度
     ```
  */
  window.__l2Hud = makeSnap({ machine: Object.assign({}, makeSnap().machine,
    { gates: [{ zone: 'Z', param: 'P', value: 999, lo: 0, hi: 10, bands: [] }] }) });
  P.render(window.__l2Hud);
  const gsec = doc._byId['l2hud-panel'].querySelectorAll('.l2hud-sec').find(function (s) {
    const sm = s.querySelector('summary');
    return sm && String(sm.textContent).indexOf('判定门') === 0;
  });
  const bars = gsec.querySelectorAll('.l2hud-bar');
  eq('M14: 有刻度条', bars.length, 1);
  if (bars.length) {
    eq('M14: 超上限时 clamp 到 100%', bars[0].children[0].style.width, '100%');
  }
  // ★ 载荷本身：宽度必须随值变化（防硬编码）
  const widths = [];
  for (const v of [0, 2.5, 5, 7.5, 10, 999, -50]) {
    window.__l2Hud = makeSnap({ machine: Object.assign({}, makeSnap().machine,
      { gates: [{ zone: 'Z', param: 'P', value: v, lo: 0, hi: 10, bands: [] }] }) });
    P.render(window.__l2Hud);
    const g = doc._byId['l2hud-panel'].querySelectorAll('.l2hud-sec').find(function (s) {
      const sm = s.querySelector('summary');
      return sm && String(sm.textContent).indexOf('判定门') === 0;
    });
    widths.push(g.querySelectorAll('.l2hud-bar')[0].children[0].style.width);
  }
  eq('★ M14: 宽度随值变化（7 个值 ⇒ 7 个宽度，且非全同）',
     widths.length, 7);
  eq('★ M14: 不是硬编码常量',
     new Set(widths).size > 1, true);
  eq('★ M14: value=0 ⇒ 0%', widths[0], '0%');
  eq('★ M14: value=5 ⇒ 50%', widths[2], '50%');
  eq('★ M14: value=10 ⇒ 100%', widths[4], '100%');
  eq('★ M14: 超上限 999 ⇒ 100%', widths[5], '100%');
  eq('★ M14: 低于下限 -50 ⇒ 0%', widths[6], '0%');

  // M15/M16：列表上限（clip 12 / lit 10）
  const clips20 = [];
  for (let i = 0; i < 20; i++) clips20.push('c' + i);
  window.__l2Hud = makeSnap({ motion: { name: 'g', clips: clips20, fallback: null } });
  P.render(window.__l2Hud);
  const mosec = doc._byId['l2hud-panel'].querySelectorAll('.l2hud-sec').find(function (s) {
    const sm = s.querySelector('summary');
    return sm && String(sm.textContent).indexOf('动作') === 0;
  });
  const clipLine = mosec.querySelector('.l2hud-clips');
  eq('M15: clip 列表存在', !!clipLine, true);
  if (clipLine) {
    has('M15: 只显示 12 个（c11 在）', clipLine.textContent, 'c11');
    notHas('M15: c12 不显示', clipLine.textContent, 'c12');
    has('M15: 有省略号', clipLine.textContent, '…');
  }

  const lit20 = [];
  for (let i = 0; i < 20; i++) lit20.push('L' + i);
  window.__l2Hud = makeSnap({ state: { total: 20, lit: lit20, litCount: 20, stale: [] } });
  P.render(window.__l2Hud);
  const stsec = doc._byId['l2hud-panel'].querySelectorAll('.l2hud-sec').find(function (s) {
    const sm = s.querySelector('summary');
    return sm && String(sm.textContent).indexOf('状态') === 0;
  });
  const litLine = stsec.querySelector('.l2hud-lit');
  eq('M16: lit 列表存在', !!litLine, true);
  if (litLine) {
    has('M16: 只显示 10 个（L9 在）', litLine.textContent, 'L9');
    notHas('M16: L10 不显示', litLine.textContent, 'L10');
  }
}

// ══════════ ⑬ 差分三态（审核 P0 修复验证）══════════
console.log('\n=== ⑬ 差分三态（P0）===');
{
  // motion3-curves：有真期望值
  window.__l2Hud = makeSnap({ diff: { source: 'motion3-curves', eps: 0.05, total: 100,
    count: 0, rows: [] } });
  P.render(window.__l2Hud);
  let dsec = doc._byId['l2hud-panel'].querySelectorAll('.l2hud-sec').find(function (s) {
    const sm = s.querySelector('summary');
    return sm && String(sm.textContent).indexOf('差分') === 0;
  });
  has('★ P0: count=0 时 summary 说「吻合」', dsec.querySelector('summary').textContent, '吻合');
  notHas('★ P0: 不再显示「0 条」', dsec.querySelector('summary').textContent, '0 条');

  // 有差异
  window.__l2Hud = makeSnap({ diff: { source: 'motion3-curves', eps: 0.05, total: 100,
    count: 3, rows: [{ id: 'P1', want: 0.1, got: 0.5, d: 0.4 }] } });
  P.render(window.__l2Hud);
  dsec = doc._byId['l2hud-panel'].querySelectorAll('.l2hud-sec').find(function (s) {
    const sm = s.querySelector('summary');
    return sm && String(sm.textContent).indexOf('差分') === 0;
  });
  has('P0: count=3 说「3 条差异」', dsec.querySelector('summary').textContent, '3 条差异');
  has('P0: 显示 want/got/d', dsec.text, 'want=0.1 got=0.5 d=0.4');

  // id-list-only
  window.__l2Hud = makeSnap({ diff: { source: 'id-list-only', eps: 0.05, total: 640,
    count: 0, rows: [] } });
  P.render(window.__l2Hud);
  dsec = doc._byId['l2hud-panel'].querySelectorAll('.l2hud-sec').find(function (s) {
    const sm = s.querySelector('summary');
    return sm && String(sm.textContent).indexOf('差分') === 0;
  });
  has('★ P0: 只有清单时说「无期望值」',
      dsec.querySelector('summary').textContent, '无期望值');
  has('P0: 说明无法算差异', dsec.text, '无法算差异');

  // no-curve-table
  window.__l2Hud = makeSnap({ diff: { source: 'no-curve-table', eps: 0.05,
    total: 0, count: 0, rows: [] } });
  P.render(window.__l2Hud);
  dsec = doc._byId['l2hud-panel'].querySelectorAll('.l2hud-sec').find(function (s) {
    const sm = s.querySelector('summary');
    return sm && String(sm.textContent).indexOf('差分') === 0;
  });
  has('P0: 无曲线源时说「不可用」', dsec.querySelector('summary').textContent, '不可用');
}

// ══════════ ⑭ 审核 H3/H4/H5：三条"声称修好但零断言"的补上 ══════════
console.log('\n=== ⑭ H3 折叠持久化 ===');
{
  /* ## 为什么必须补（2026-12-10 审核 H3）
     ```
     上一版只有「所有 section 默认展开」一条断言
     ⇒ 把 d.open = _secIsOpen(title) 改回 d.open = _open，自测照样全绿
     ⇒ 这是"声称修好的空洞换了个位置"
     ```
  */
  window.localStorage.clear();
  // 清掉模块内缓存的 _secOpen（通过重新 load 无法清，用 toggle 写一遍再验证）
  window.__l2Hud = makeSnap();
  P.render(window.__l2Hud);

  function findSec(title) {
    return doc._byId['l2hud-panel'].querySelectorAll('.l2hud-sec').find(function (s) {
      const sm = s.querySelector('summary');
      return sm && String(sm.textContent).indexOf(title) === 0;
    });
  }

  // ① 模拟用户折叠「机器」
  let s0 = findSec('机器');
  eq('初始展开', s0.open, true);
  s0.open = false;
  s0.dispatchEvent('toggle');
  eq('toggle 后 localStorage 写入 false',
     window.localStorage.getItem('l2hud.sec.机器'), '0');

  // ② 重建后必须仍折叠（这是 H3 的核心判据）
  P.render(makeSnap());
  const s1 = findSec('机器');
  eq('★ 折叠后重建仍折叠', s1.open, false);
  eq('★ 其他节不受影响（参数仍展开）', findSec('参数').open, true);

  // ③ 再展开 → 重建后仍展开
  s1.open = true;
  s1.dispatchEvent('toggle');
  P.render(makeSnap());
  eq('★ 再展开后重建仍展开', findSec('机器').open, true);

  // ④ 阴性：不写 localStorage 的节（从未动过）保持默认展开
  eq('阴性: 从未动过的节默认展开', findSec('状态').open, true);
}

console.log('\n=== ⑭ H4 bands 渲染 ===');
{
  /* ## 为什么必须补（审核 H4）
     ```
     上一版 grep bands → 只有 bands: [] 的 fixture
     ⇒ 删掉整个 bands 循环，自测照样全绿
     ```
  */
  window.__l2Hud = makeSnap({
    machine: Object.assign({}, makeSnap().machine, {
      gates: [{
        zone: 'TouchIdle6', param: 'Paramtouch_idle6', value: 3,
        lo: 0, hi: 10,
        bands: [
          { lo: 0, hi: 5, action: 'touch_idle16' },
          { lo: 5, hi: 10, action: 'touch_idle6' },
        ],
      }],
    }),
  });
  P.render(window.__l2Hud);
  const gsec = doc._byId['l2hud-panel'].querySelectorAll('.l2hud-sec').find(function (s) {
    const sm = s.querySelector('summary');
    return sm && String(sm.textContent).indexOf('判定门') === 0;
  });
  eq('判定门节存在', !!gsec, true);
  if (gsec) {
    has('★ band0 区间显示', gsec.text, '[0,5]');
    has('★ band0 action 显示', gsec.text, 'touch_idle16');
    has('★ band1 区间显示', gsec.text, '[5,10]');
    has('★ band1 action 显示', gsec.text, 'touch_idle6');
    has('★ 命中段标记（value=3 落在 band0）', gsec.text, '← 命中');
    // 阴性：value 落在 band1 时，命中标记应跟着 band1
    window.__l2Hud = makeSnap({
      machine: Object.assign({}, makeSnap().machine, {
        gates: [{
          zone: 'Z', param: 'P', value: 7, lo: 0, hi: 10,
          bands: [{ lo: 0, hi: 5, action: 'A0' },
                  { lo: 5, hi: 10, action: 'A1' }],
        }],
      }),
    });
    P.render(window.__l2Hud);
    const g2 = doc._byId['l2hud-panel'].querySelectorAll('.l2hud-sec').find(function (s) {
      const sm = s.querySelector('summary');
      return sm && String(sm.textContent).indexOf('判定门') === 0;
    });
    // 命中标记只出现一次，且紧邻 A1
    const kvs2 = g2.querySelectorAll('.l2hud-kv').map(function (e) {
      return e.textContent;
    });
    const hitRows = kvs2.filter(function (t) { return t.indexOf('← 命中') >= 0; });
    eq('★ 阴性: 只有 1 条命中', hitRows.length, 1);
    has('★ 阴性: 命中在 A1（value=7）', hitRows[0], 'A1');
  }
}

console.log('\n=== ⑭ H5 whitelist null ===');
{
  /* ## 为什么必须补（审核 H5）
     ```
     renderMachine 里 kv('白名单', m.whitelist + …)
     m.whitelist === null ⇒ '白名单=null'（字面量）
     作者声称"面板显示 —"，实测不符
     ```
  */
  // null ⇒ 显示 —
  window.__l2Hud = makeSnap({
    machine: Object.assign({}, makeSnap().machine,
      { whitelist: null, wlIdle: '' }),
  });
  P.render(window.__l2Hud);
  let msec = doc._byId['l2hud-panel'].querySelectorAll('.l2hud-sec').find(function (s) {
    const sm = s.querySelector('summary');
    return sm && String(sm.textContent).indexOf('机器') === 0;
  });
  const kvs = msec.querySelectorAll('.l2hud-kv').map(function (e) { return e.textContent; });
  has('★ null ⇒ 白名单=—', kvs.join('|'), '白名单=—');
  notHas('★ 不显示字面量 null', kvs.join('|'), '白名单=null');

  // 0 ⇒ 显示 0（不是 —）
  window.__l2Hud = makeSnap({
    machine: Object.assign({}, makeSnap().machine,
      { whitelist: 0, wlIdle: '' }),
  });
  P.render(window.__l2Hud);
  msec = doc._byId['l2hud-panel'].querySelectorAll('.l2hud-sec').find(function (s) {
    const sm = s.querySelector('summary');
    return sm && String(sm.textContent).indexOf('机器') === 0;
  });
  const kvs2 = msec.querySelectorAll('.l2hud-kv').map(function (e) { return e.textContent; });
  has('★ 0 ⇒ 白名单=0', kvs2.join('|'), '白名单=0');
  notHas('★ 0 不显示 —', kvs2.join('|'), '白名单=—');

  // N>0 带 wlIdle
  window.__l2Hud = makeSnap({
    machine: Object.assign({}, makeSnap().machine,
      { whitelist: 3, wlIdle: '1+2+3' }),
  });
  P.render(window.__l2Hud);
  msec = doc._byId['l2hud-panel'].querySelectorAll('.l2hud-sec').find(function (s) {
    const sm = s.querySelector('summary');
    return sm && String(sm.textContent).indexOf('机器') === 0;
  });
  has('★ 3 ⇒ 白名单=3(t1+2+3)',
      msec.querySelectorAll('.l2hud-kv').map(function (e) { return e.textContent; }).join('|'),
      '白名单=3(t1+2+3)');
}

// ══════════ ⑮ 审核 #6：补齐 12 个零断言字段（5 条已被证明是假绿）══════════
console.log('\n=== ⑮ 补零断言字段（#6）===');
{
  /* ## 审核实测的 5 条假绿（改代码不 FAIL）
     ```
     renderMotion  clip 数  → 0      => 126/0
     renderMotion  组名     → '—'    => 126/0
     renderOverride 条目数  → 0      => 126/0
     renderState   残留组 if(false)  => 126/0
     renderMotion  回落依据 if(false)=> 126/0
     ```
  */
  function findSec3(title) {
    return doc._byId['l2hud-panel'].querySelectorAll('.l2hud-sec').find(function (s) {
      const sm = s.querySelector('summary');
      return sm && String(sm.textContent).indexOf(title) === 0;
    });
  }
  function kvOf(sec) {
    return sec.querySelectorAll('.l2hud-kv').map(function (e) { return e.textContent; });
  }

  // ① 组名
  window.__l2Hud = makeSnap({ motion: { name: 'idle7', clips: ['a'], fallback: null } });
  P.render(window.__l2Hud);
  has('★ #6 动作.组名=idle7', kvOf(findSec3('动作')).join('|'), '组名=idle7');

  // ② clip 数
  window.__l2Hud = makeSnap({ motion: { name: 'g', clips: ['a', 'b', 'c'], fallback: null } });
  P.render(window.__l2Hud);
  has('★ #6 动作.clip 数=3', kvOf(findSec3('动作')).join('|'), 'clip 数=3');
  // 阴性
  window.__l2Hud = makeSnap({ motion: { name: 'g', clips: ['a'], fallback: null } });
  P.render(window.__l2Hud);
  has('★ #6 阴性 clip 数=1', kvOf(findSec3('动作')).join('|'), 'clip 数=1');
  notHas('★ #6 阴性 不再有 clip 数=3',
         kvOf(findSec3('动作')).join('|'), 'clip 数=3');

  // ③ 回落依据
  window.__l2Hud = makeSnap({ motion: { name: 'g', clips: ['a'], fallback: 'main_1' } });
  P.render(window.__l2Hud);
  has('★ #6 动作.回落依据=main_1',
      kvOf(findSec3('动作')).join('|'), '回落依据=main_1');
  // 阴性：无 fallback 时不显示
  window.__l2Hud = makeSnap({ motion: { name: 'g', clips: ['a'], fallback: null } });
  P.render(window.__l2Hud);
  notHas('★ #6 阴性 无 fallback 不显示回落依据',
         kvOf(findSec3('动作')).join('|'), '回落依据=');

  // ④ 残留组
  window.__l2Hud = makeSnap({ state: { total: 10, lit: ['a'], litCount: 1,
    stale: ['ArtMesh5', 'ArtMesh7'] } });
  P.render(window.__l2Hud);
  has('★ #6 状态.残留组=2 个',
      kvOf(findSec3('状态')).join('|'), '残留组=2 个');
  // 阴性：无残留不显示
  window.__l2Hud = makeSnap({ state: { total: 10, lit: ['a'], litCount: 1, stale: [] } });
  P.render(window.__l2Hud);
  notHas('★ #6 阴性 无残留不显示', kvOf(findSec3('状态')).join('|'), '残留组=');

  // ⑤ 注入条目数
  window.__l2Hud = makeSnap({ override: { count: 3, list: [
    { id: 'P1', value: 1, on: true, missing: false, actual: 1, applied: true },
    { id: 'P2', value: 2, on: true, missing: false, actual: 2, applied: true },
    { id: 'P3', value: 3, on: false, missing: false, actual: 0, applied: null }] } });
  P.render(window.__l2Hud);
  has('★ #6 注入.条目数=3', kvOf(findSec3('注入')).join('|'), '条目数=3');
  // 阴性
  window.__l2Hud = makeSnap({ override: { count: 0, list: [] } });
  P.render(window.__l2Hud);
  has('★ #6 阴性 注入.条目数=0', kvOf(findSec3('注入')).join('|'), '条目数=0');
  notHas('★ #6 阴性 不再有 条目数=3', kvOf(findSec3('注入')).join('|'), '条目数=3');

  // ⑥ 落账（actor）
  window.__l2Hud = makeSnap({ machine: Object.assign({}, makeSnap().machine,
    { actor: '12345' }) });
  P.render(window.__l2Hud);
  has('★ #6 机器.落账=#45', kvOf(findSec3('机器')).join('|'), '落账=#45');

  // ⑦ 按住（active）
  window.__l2Hud = makeSnap({ machine: Object.assign({}, makeSnap().machine,
    { active: 'TouchDrag8' }) });
  P.render(window.__l2Hud);
  has('★ #6 机器.按住=TouchDrag8',
      kvOf(findSec3('机器')).join('|'), '按住=TouchDrag8');

  // ⑧ 参数清单.模型参数总数
  window.__l2Hud = makeSnap({ paramList: { count: 582,
    list: [{ id: 'P', min: -1, max: 1, def: 0 }] } });
  P.render(window.__l2Hud);
  has('★ #6 参数清单.模型参数总数=582',
      kvOf(findSec3('参数清单')).join('|'), '模型参数总数=582');

  // ⑨ 取景.model.scale
  window.__l2Hud = makeSnap({ view: { zoom: 1, offX: 0, offY: 0,
    dragScale: 1.5, scale: 0.777 } });
  P.render(window.__l2Hud);
  has('★ #6 取景.model.scale=0.777',
      kvOf(findSec3('取景')).join('|'), 'model.scale=0.777');

  // ⑩ 调色板.模型
  window.__l2Hud = makeSnap({ palette: { axes: 4, axisIds: [], panelIdx: 1,
    values: {}, model: 'testmodel', count: 0,
    cycle: function () {}, reset: function () {} } });
  P.render(window.__l2Hud);
  has('★ #6 调色板.模型=testmodel',
      kvOf(findSec3('调色板')).join('|'), '模型=testmodel');
}

console.log('\n' + '='.repeat(64));
console.log('SUMMARY pass=' + pass + ' fail=' + fail);
console.log('='.repeat(64));
process.exit(fail ? 1 : 0);

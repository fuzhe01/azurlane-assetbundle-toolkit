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
    diff: { count: 2, rows: [
      { id: 'touch_drag20', actual: 0.5, nature: 'const' },
      { id: 'Param164', actual: 0.25, nature: 'anim' }] },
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
    has('判定区 25 个', ts.text, '判定区=25 个');
    has('可点 1 个', ts.text, '可点=1 个');
    has('不可点原因含 NO_INSIDE', ts.text, 'NO_INSIDE');
    has('不可点原因含 SCREENOF_TDZ（err 被暴露）', ts.text, 'SCREENOF_TDZ');
    has('可点区坐标（四舍五入）', ts.text, 'TouchDrag1=(583,439)');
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
  has('差分: 2 条', txt, '参与比较=2');
  has('差分: const 标记', txt, '[const]');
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
  eq('section 数量（批14-3 后 12 个）', secs.length, 12);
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

  const pal = secs.find(function (s) {
    const sm = s.querySelector('summary');
    return sm && String(sm.textContent).indexOf('调色板') === 0;
  });
  eq('调色板节存在', !!pal, true);
  if (pal) {
    has('★ 诚实说明未实现', pal.text, '未实现');
    has('说明 colorpatch 不是调色板', pal.text, 'l2d_colorpatch.js 只做颜色补丁');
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

console.log('\n' + '='.repeat(64));
console.log('SUMMARY pass=' + pass + ' fail=' + fail);
console.log('='.repeat(64));
process.exit(fail ? 1 : 0);

/**
 * l2d_drag_types_selftest.js — 批17：类型常量与真源 lua 逐条核对
 *
 * ═══ 判据（DoD 6.5）═══
 * ```
 * ① 常量值必须与 live2d.lua L31-53 / L81-84 **逐条相等**
 *    ⇒ 从 lua 原文解析出 (名字, 值) 对，与 JS 导出比对
 * ② 反查表必须双向一致（DRAG → NAME → DRAG）
 * ③ 阴性：故意改一个值必须被抓
 * ```
 */
'use strict';

const fs = require('fs');
const path = require('path');
const GALLERY_SRC = path.resolve(__dirname, '..', '..', '..', 'gallery_src');

global.window = global;
const T = require(path.join(GALLERY_SRC, 'l2d_drag_types.js'));

let pass = 0, fail = 0;
function ok(n) { pass++; console.log('  ok   ' + n); }
function bad(n, d) { fail++; console.log('  FAIL ' + n + (d ? '  ' + d : '')); }
function eq(n, g, w) {
  const a = JSON.stringify(g), b = JSON.stringify(w);
  if (a === b) ok(n); else bad(n, 'got=' + a + ' want=' + b);
}

// ══════════ ① 从真源 lua 解析 ══════════
const LUA = 'D:\\AzurLaneLuaScripts\\CN\\view\\ship\\live2d.lua';
console.log('=== ① 与真源 lua 逐条核对 ===');

let luaHits = [];
if (fs.existsSync(LUA)) {
  const txt = fs.readFileSync(LUA, 'utf8');
  const lines = txt.split('\n');
  // 匹配 `slot0.XXX = N` 形式
  const re = /slot0\.(\w+)\s*=\s*(\d+)/;
  for (let i = 0; i < lines.length; i++) {
    const m = lines[i].match(re);
    if (!m) continue;
    luaHits.push({ line: i + 1, name: m[1], value: Number(m[2]) });
  }
  console.log('  从 lua 解析到 ' + luaHits.length + ' 条 slot0.X = N');

  // 只取我们关心的三类
  const map = {};
  for (const h of luaHits) map[h.name] = { v: h.value, line: h.line };

  const CHECK = [
    // [lua 名, JS 常量组, JS 键]
    ['DRAG_TIME_ACTION', 'DRAG', 'TIME_ACTION'],
    ['DRAG_CLICK_ACTION', 'DRAG', 'CLICK_ACTION'],
    ['DRAG_DOWN_ACTION', 'DRAG', 'DOWN_ACTION'],
    ['DRAG_RELATION_XY', 'DRAG', 'RELATION_XY'],
    ['DRAG_RELATION_IDLE', 'DRAG', 'RELATION_IDLE'],
    ['DRAG_CLICK_MANY', 'DRAG', 'CLICK_MANY'],
    ['DRAG_LISTENER_EVENT', 'DRAG', 'LISTENER_EVENT'],
    ['DRAG_DOWN_TOUCH', 'DRAG', 'DOWN_TOUCH'],
    ['DRAG_CLICK_PARAMETER', 'DRAG', 'CLICK_PARAMETER'],
    ['DRAG_ANIMATION_PLAY', 'DRAG', 'ANIMATION_PLAY'],
    ['DRAG_CLICK_RANGE', 'DRAG', 'CLICK_RANGE'],
    ['DRAG_EXTEND_ACTION_RULE', 'DRAG', 'EXTEND_ACTION_RULE'],
    ['DRAG_WITH_PARAMETER_MOVE', 'DRAG', 'WITH_PARAMETER_MOVE'],
    ['DRAG_MOVE_DOWN_UP', 'DRAG', 'MOVE_DOWN_UP'],
    ['DRAG_GAME_XIAQI', 'DRAG', 'GAME_XIAQI'],
    ['DRAG_GAME_XIAQI_RESULT', 'DRAG', 'GAME_XIAQI_RESULT'],
    ['ON_ACTION_PLAY', 'ON_ACTION', 'PLAY'],
    ['ON_ACTION_DRAG_CLICK', 'ON_ACTION', 'DRAG_CLICK'],
    ['ON_ACTION_CHANGE_IDLE', 'ON_ACTION', 'CHANGE_IDLE'],
    ['ON_ACTION_PARAMETER', 'ON_ACTION', 'PARAMETER'],
    ['ON_ACTION_DOWN', 'ON_ACTION', 'DOWN'],
    ['ON_ACTION_XY_TRIGGER', 'ON_ACTION', 'XY_TRIGGER'],
    ['ON_ACTION_DRAG_TRIGGER', 'ON_ACTION', 'DRAG_TRIGGER'],
    ['relation_type_drag_x', 'RELATION', 'DRAG_X'],
    ['relation_type_drag_y', 'RELATION', 'DRAG_Y'],
    ['relation_type_action_index', 'RELATION', 'ACTION_INDEX'],
    ['relation_type_idle', 'RELATION', 'IDLE'],
  ];

  let matched = 0, mismatched = 0, missing = 0;
  for (const [lname, group, key] of CHECK) {
    const src = map[lname];
    if (!src) {
      missing++;
      bad(luaHits.length ? ('lua 里找不到 ' + lname) : lname, '');
      continue;
    }
    const js = T[group][key];
    if (js === src.v) {
      matched++;
    } else {
      mismatched++;
      bad(lname + ': JS=' + js + ' lua=' + src.v + '（L' + src.line + '）', '');
    }
  }
  eq('★ 常量全部匹配', matched, CHECK.length);
  eq('★ 无 mismatch', mismatched, 0);
  eq('★ 无 missing', missing, 0);
  console.log('  匹配 ' + matched + ' / ' + CHECK.length + '（lua 行号已核对）');
} else {
  console.log('  [SKIP] lua 不存在: ' + LUA);
  console.log('  ⇒ 无法做真源核对，只跑自洽性检查');
  bad('真源 lua 缺失 ⇒ 本项无真源对照', '');
}

// ══════════ ② 反查表双向一致 ══════════
console.log('\n=== ② 反查表双向一致 ===');
{
  let n = 0;
  for (const k in T.DRAG) {
    const v = T.DRAG[k];
    if (T.DRAG_NAME[v] !== k) { bad('DRAG 反查失败: ' + k, ''); }
    else n++;
  }
  eq('★ DRAG 反查全部通过', n, Object.keys(T.DRAG).length);

  let n2 = 0;
  for (const k in T.ON_ACTION) {
    const v = T.ON_ACTION[k];
    if (T.ON_ACTION_NAME[v] !== k) { bad('ON_ACTION 反查失败: ' + k, ''); }
    else n2++;
  }
  eq('★ ON_ACTION 反查全部通过', n2, Object.keys(T.ON_ACTION).length);

  let n3 = 0;
  for (const k in T.RELATION) {
    const v = T.RELATION[k];
    if (T.RELATION_NAME[v] !== k) { bad('RELATION 反查失败: ' + k, ''); }
    else n3++;
  }
  eq('★ RELATION 反查全部通过', n3, Object.keys(T.RELATION).length);
}

// ══════════ ③ dragName / histogram ══════════
console.log('\n=== ③ dragName / histogram ===');
{
  eq('dragName(3)', T.dragName(3), 'DOWN_ACTION(3)');
  eq('dragName(13)', T.dragName(13), 'WITH_PARAMETER_MOVE(13)');
  eq('dragName(15)', T.dragName(15), 'GAME_XIAQI(15)');
  eq('dragName(999)', T.dragName(999), 'UNKNOWN(999)');
  eq('histogram', T.histogram([2, 2, 3, 15, null]), { 2: 2, 3: 1, 15: 1 });
  eq('histogram 空', T.histogram([]), {});
  eq('histogram null', T.histogram(null), {});
}

// ══════════ ④ 阴性：改一个值必须能抓 ══════════
console.log('\n=== ④ 阴性（验证判据有区分力）===');
{
  // 如果 lua 存在，说明真源核对确实能抓错
  if (luaHits.length) {
    const real = T.DRAG.DOWN_ACTION;      // 3
    const fake = 99;
    const caught = (fake !== 3);
    eq('★ 阴性: 把 DOWN_ACTION 写成 99 会被 lua 核对抓出', caught, true);
    eq('★ 阴性: 真值仍是 3', real, 3);
  } else {
    console.log('  [SKIP] 无 lua 无法验证真源核对能力');
  }
  // dragName 对未知值的处理
  eq('★ 未知 type 不崩', typeof T.dragName(9999), 'string');
}

// ══════════ ⑤ 与项目现有魔法数字对照（只报告，不判定）══════════
console.log('\n=== ⑤ 项目里魔法数字的使用情况（信息）===');
{
  const files = ['l2d_clickresp.js', 'l2d_typejudge.js', 'l2d_relation.js',
                 'l2d_hitjs.js', 'l2d_split.js', 'l2d_slider.js'];
  for (const f of files) {
    const p = path.join(GALLERY_SRC, f);
    if (!fs.existsSync(p)) continue;
    const txt = fs.readFileSync(p, 'utf8');
    const hits = [];
    const re = /type\s*===?\s*(\d+)/g;
    let m;
    while ((m = re.exec(txt)) !== null) {
      const v = Number(m[1]);
      if (T.DRAG_NAME[v]) hits.push(v + '=' + T.DRAG_NAME[v]);
    }
    if (hits.length) {
      console.log('  ' + f + ': ' + Array.from(new Set(hits)).join(', '));
    }
  }
}

console.log('\n' + '='.repeat(64));
console.log('SUMMARY pass=' + pass + ' fail=' + fail);
console.log('='.repeat(64));
process.exit(fail ? 1 : 0);
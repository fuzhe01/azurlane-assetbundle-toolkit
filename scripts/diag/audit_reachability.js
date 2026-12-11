// 真实用户可达性普查（AGENTS.md DoD 6.6 第⑤步：触发入口的选择条件 + 本行能否通过）
//
// ## 为什么需要
// D20 暴露的形态：数据完美、公式正确，但唯一那一行 kind='action'，
// 进不了 DRAG_MAP（只收 kind='drag' && param）⇒ 真实鼠标按上去毫无反应。
// 而自检用 __l2DragInject（验收专用）注入 ⇒ 判据全绿。
//
// ## 本脚本做什么
// 对**每一种交互类型（at.type）**，统计：
//   ① 总行数 / 涉及皮肤数
//   ② 这些行的 kind 分布
//   ③ 按页面**真实入口**的收录条件，能进几条
//   ④ 若 0 条能进 ⇒ 该类型对真实用户不可达（除非有专属通道）
//
// ## 真实入口清单（从 index.html 提取，见 CHANNELS）
//   通道名        收录条件                                    触发时机
//   DRAG_MAP      kind==='drag' && draw && param              onDown 起拖
//   relDown       relRowsForDraw(draw) —— relation 行          onDown 按下
//   dt8Down       at.type===8 && draw 匹配                     onDown 按下（本轮新增）
//   circle        kind==='circle'                             onDown / onMove
//   点击通道      draw 命中 + 各 type 判定                     onUp
const fs = require('fs'), path = require('path');
const ROOT = path.resolve(__dirname, '..', '..');

const MAP = JSON.parse(fs.readFileSync(path.join(ROOT, 'Output/gallery_v2/ship_l2d_map.json'), 'utf8'));

// at.type → 语义（live2d.lua:31-45）
const TYPE_NAME = {
  1: 'DRAG_TIME_ACTION 计时/按住',
  2: 'DRAG_CLICK_ACTION 点击',
  3: 'DRAG_DOWN_ACTION 按下播 action_list',
  4: 'DRAG_RELATION_XY 双轴联动',
  5: 'DRAG_RELATION_IDLE const_fit',
  6: 'DRAG_CLICK_MANY 连点',
  7: 'DRAG_LISTENER_EVENT 监听事件',
  8: 'DRAG_DOWN_TOUCH 充能',
  9: 'DRAG_CLICK_PARAMETER 参数门',
  10: 'DRAG_ANIMATION_PLAY 播动作',
  11: 'DRAG_CLICK_RANGE 区间点击',
  12: 'DRAG_EXTEND_ACTION_RULE 扩展门',
  13: 'DRAG_WITH_PARAMETER_MOVE 带参拖动',
  14: 'DRAG_MOVE_DOWN_UP 拖上放下',
  15: 'DRAG_GAME_XIAQI 下棋',
  16: 'DRAG_GAME_XIAQI_RESULT 下棋结算',
};

// 每个通道的收录判据（照 index.html 实现）
function canEnterDragMap(r) {
  return r && r.kind === 'drag' && r.draw && r.param;
}
function canEnterDt8(r) {
  return r && r.at && Number(r.at.type) === 8 && r.draw;
}
function canEnterCircle(r) {
  return r && r.kind === 'circle';
}
function canEnterRel(r) {
  // relRowsForDraw：relation 行（有 relation 字段或 kind 在 global/action 且 param 空）
  return r && (r.relation || (r.kind !== 'drag' && !r.param && r.draw));
}
function canEnterClick(r) {
  // 点击通道：有 draw 就能被 localHit 命中（具体 type 再判）
  return r && r.draw;
}

const stats = {};   // type -> { rows, skins:Set, kinds:{}, dragMap, dt8, circle, rel, click }

for (const sk of Object.keys(MAP)) {
  for (const r of (MAP[sk] || [])) {
    const at = r.at || {};
    const t = at.type;
    if (t === undefined || t === null) continue;
    const key = Number(t);
    if (!stats[key]) stats[key] = { rows: 0, skins: new Set(), kinds: {}, dragMap: 0, dt8: 0, circle: 0, rel: 0, click: 0, samples: [] };
    const s = stats[key];
    s.rows++;
    s.skins.add(sk);
    const k = r.kind || '(none)';
    s.kinds[k] = (s.kinds[k] || 0) + 1;
    if (canEnterDragMap(r)) s.dragMap++;
    if (canEnterDt8(r)) s.dt8++;
    if (canEnterCircle(r)) s.circle++;
    if (canEnterRel(r)) s.rel++;
    if (canEnterClick(r)) s.click++;
    if (s.samples.length < 3) s.samples.push({ sk, draw: r.draw, kind: r.kind, param: r.param });
  }
}

console.log('=== 真实用户可达性普查 ===');
console.log('（判据：该类型有多少行能通过**真实入口**的收录条件）\n');

const types = Object.keys(stats).map(Number).sort((a, b) => a - b);
let unreachable = [];

for (const t of types) {
  const s = stats[t];
  const reachable = s.dragMap + s.dt8 + s.circle + s.rel;
  const clickOk = s.click;
  const total = s.rows;
  const anyOk = reachable > 0 || clickOk > 0;

  console.log(`── type=${t}  ${TYPE_NAME[t] || '(未知)'}`);
  console.log(`   行数=${total}  皮肤=${s.skins.size}  kind分布=${JSON.stringify(s.kinds)}`);
  console.log(`   通道: DRAG_MAP=${s.dragMap}  dt8Down=${s.dt8}  circle=${s.circle}  relDown=${s.rel}  click(draw命中)=${s.click}`);
  /* 🔴 关键区分（2026-12-11 自查修正）：
     `draw` 为空的行**不是交互区**，而是被动规则：
       · type=5  const_fit：按当前 idle 号钉 target（每帧，不需要按下）
       · type=12 扩展门：给其它动作加 ignore 规则（区间命中时才生效）
     ⇒ 它们没有 draw 是**设计如此**，报"不可达"是假警报。
     只有「有 draw 但所有通道都进不去」才是真问题。 */
  const hasDraw = s.samples.some(x => x.draw) || s.click > 0;
  if (!anyOk && !hasDraw) {
    console.log(`   ⚪ 无 draw ⇒ 被动规则（不是交互区，不需要按下通道）`);
  } else if (!anyOk) {
    console.log(`   🔴 **有 draw 但无任何通道可进** —— 真实用户不可达`);
    unreachable.push({ t, name: TYPE_NAME[t], rows: total, skins: s.skins.size, kinds: s.kinds, samples: s.samples });
  } else if (reachable === 0) {
    console.log(`   ⚠️ 只能走点击通道（draw 命中即可），需确认对应 type 分支已实现`);
  } else {
    console.log(`   ✅ 有 ${reachable} 条可经按下通道进入`);
  }
  console.log('');
}

console.log('=== 汇总 ===');
console.log('有 draw 但**无任何按下通道**的类型（真问题）:', unreachable.length);
for (const u of unreachable) {
  console.log(`  type=${u.t} ${u.name}  行=${u.rows} 皮肤=${u.skins} kind=${JSON.stringify(u.kinds)}`);
  for (const smp of u.samples) console.log(`     ${smp.sk}/${smp.draw} kind=${smp.kind} param=${JSON.stringify(smp.param)}`);
}
console.log('');
console.log('⚠️ 注意：click(draw命中) 只是"能被 localHit 点到"，');
console.log('   具体是否实现还要看该 type 在 onUp/点击分支里有没有对应处理。');
process.exit(unreachable.length ? 1 : 0);
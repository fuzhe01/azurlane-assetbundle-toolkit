// 真实用户可达性普查（v2，逐行判据）
//
// ## v1 为什么是废的（2026-12-11 audit-reachability 的 REJECT）
// ```js
// canEnterClick = !!r.draw                    // :61-64
// hasDraw       = samples.some(x=>x.draw) || s.click>0
// anyOk         = reachable>0 || s.click>0
// if (!anyOk && !hasDraw) → 被动规则
// else if (!anyOk)        → 不可达       ← 与 click>0 互斥，**结构上恒空**
// ```
// `click` 与 `hasDraw` 同一条件 ⇒ `unreachable` 恒空，与数据无关。
// 阴性对照实测：把 D20 缺陷改回去，v1 仍判 ✅OK ⇒ **零区分力**。
//
// ## v2 的做法：逐行判「这一行能不能被真实用户触发」
// 对每一行按**真实入口链**依次检查，任一环节失败即记为不可达，并给出失败环节：
//
//   环节 1  该 draw 名是否出现在模型的 **HitAreas** 里？
//           （localHit 只从 hitAreas 取名字 —— index.html:10427-10462）
//           不在 ⇒ 永久点不到。**这是 v1 完全漏掉的硬前置。**
//   环节 2  该行是否**有 draw**？（无 draw ⇒ 不是交互区，属被动规则）
//   环节 3  按 kind/type 找对应的入口：
//             action + (action|action_list|relation.map)  → ACTION_MAP → fireTrigger
//             type=8                                      → dt8Down
//             type=15 且 kind 非 action                  → __l2FireTrigger 的 t15 直通
//             kind='circle'                               → STATE_TOGGLES
//             relation && relation.xy                     → relDown
//             type=5 / type=12（无 draw）                  → 被动规则（不判）
//           都对不上 ⇒ **无入口**
//   环节 4  该行是否被 `ignore_action` 永久挡住？**不** —— 只在播动作时挡，不是永久
//           （真源 live2ddrag.lua:236，这里只记录不判红）
//
// ## 阴性对照（必须能抓出真缺陷）
// 用 v2 跑「D20 修复前」的假设：把 dt8Down 通道拿掉 ⇒ type=8 那一行必须报不可达。
// 脚本内置该对照（--negate-d20），不通过则整体判 FAIL。
const fs = require('fs'), path = require('path');
const ROOT = path.resolve(__dirname, '..', '..');
const MAP = JSON.parse(fs.readFileSync(path.join(ROOT, 'Output/gallery_v2/ship_l2d_map.json'), 'utf8'));
const L2D_DIR = path.join(ROOT, 'Output', 'Live2D');

const NEGATE_D20 = process.argv.includes('--negate-d20');

// ── 模型侧事实：HitAreas（localHit 的唯一来源）
const HA_CACHE = {};
function hitAreasFor(skin) {
  if (HA_CACHE[skin]) return HA_CACHE[skin];
  const p = path.join(L2D_DIR, skin, skin + '.model3.json');
  let set = new Set();
  if (fs.existsSync(p)) {
    try {
      const m = JSON.parse(fs.readFileSync(p, 'utf8'));
      set = new Set((m.HitAreas || []).map(h => h && h.Id).filter(Boolean));
    } catch (e) {}
  }
  HA_CACHE[skin] = set;
  return set;
}

// ── 模型侧事实：moc3 名字集合（判断 draw 是否真存在于模型）
const MOC3_CACHE = {};
function moc3NamesFor(skin) {
  if (MOC3_CACHE[skin] !== undefined) return MOC3_CACHE[skin];
  const p = path.join(L2D_DIR, skin, skin + '.moc3');
  if (!fs.existsSync(p)) { MOC3_CACHE[skin] = null; return null; }
  const buf = fs.readFileSync(p);
  const names = new Set();
  let cur = [];
  for (let i = 0; i < buf.length; i++) {
    const c = buf[i];
    if (c >= 0x20 && c < 0x7f) cur.push(c);
    else { if (cur.length >= 3) names.add(Buffer.from(cur).toString('latin1')); cur = []; }
  }
  if (cur.length >= 3) names.add(Buffer.from(cur).toString('latin1'));
  MOC3_CACHE[skin] = names;
  return names;
}

// ── 逐行判定
function judgeRow(sk, r) {
  const draw = r.draw ? String(r.draw) : '';
  const at = r.at || {};
  const type = (at.type !== undefined && at.type !== null) ? Number(at.type) : null;
  const kind = r.kind || '';

  // 环节 2：无 draw ⇒ 只有「被动规则」一种可能（localHit 永远返回不了空名）
  //        具体是哪一类被动规则，见下面 5 条；认不出才算真问题。
  if (!draw) {
    // a) type=5 const_fit / type=12 扩展门 / kind=typed —— 早期已知
    if (type === 5 || type === 12 || kind === 'typed') {
      return { ok: true, why: 'passive:const_fit/extend/typed', type, kind, draw };
    }
    // b) type=10 DRAG_ANIMATION_PLAY —— **每帧自动通道**
    //    真源 live2ddrag.lua:1137-1174 是纯自动（无 checkClickAction / 无 _active）
    //    页面实现位置：index.html:17219-17250（每帧，paramExec.commit 之前）
    //    注释明确写「fireTrigger 只有 1 个调用点（点击命中），挂它上面等于没实现
    //              ⇒ 正确位置 = 这里（每帧）」⇒ 无 draw 是**设计如此**。
    //    实测：mojiaduoer_3 的 4 行 type=10 正是靠 trigger_name+trigger_index+
    //          parameter_range 三条件每帧判定，已实现（含组内二次分诊）。
    if (type === 10) {
      return { ok: true, why: 'passive:type10-perframe-auto', type, kind, draw };
    }
    // c) 有 state_sets —— 由 `_truthStateFor` 按**动作名/参数名**写入
    //    （index.html:5257-5310），或由别的区点击时广播 listener 消费。
    //    ⚠️ 2026-12-11 audit 指出：原判据只认 `type===7 && 有 state_sets`，
    //       漏了非 type7 但同样带 state_sets 的行（实际 81 行里含多种 type）。
    if (r.state_sets && Object.keys(r.state_sets).length) {
      return { ok: true, why: 'passive:state-sets', type, kind, draw };
    }
    // d) react_pos —— 视线/身体角度**每帧跟随鼠标**（index.html:9168-9218，
    //    `_reactPosRows` 按 param 收，不看 draw）。audit 实测全库 99 行。
    //    真源 103 行 react_pos 里 0 行有 action_trigger ⇒ 设计上就不是点击区。
    if (r.react_pos_x || r.react_pos_y || r.reactX || r.reactY) {
      return { ok: true, why: 'passive:react-pos', type, kind, draw };
    }
    // e) gyro 行 —— 设备倾斜驱动（l2d_runtime_meta.json 的 gyro 表，14 行）
    if (r.gyro || r.gyro_x || r.gyro_y || r.gyro_z) {
      return { ok: true, why: 'passive:gyro', type, kind, draw };
    }
    // f) **circle 行（无 draw）** —— `at.circle=true` 是「参数切档区」，
    //    页面在 index.html:3051-3066 用 `at.circle && at.target` 处理，
    //    不依赖 draw 名（真源 :121-131 的 offset_circle / circle 判定也是按坐标）。
    //    audit 实测 6 行（sailimiye_2 ×2 / wuqi_3 / wuqi_3_hx / z13_2 / ougen_8）。
    if (type === 2 && (r.at && r.at.circle === true)) {
      return { ok: true, why: 'passive:circle-param-switch', type, kind, draw };
    }
    // f2) `listener_data`（无 `state_sets` 的 type=7 行）—— 同一机制的另一种导出形态。
    //    ougen_8 idx24 实测只有 `listener_data.change`、没有 `state_sets`，
    //    而页面 `_zoneStateFor`（index.html:5594）**直接读 `listener_data.change`**
    //    ⇒ 它同样被驱动，不是"不可达"。原判据只认 `state_sets`，漏了这 1 行。
    if (r.listener_data && r.listener_data.change) {
      return { ok: true, why: 'passive:listener-data', type, kind, draw };
    }
    // g) **type==nil 且无 offset** ⇒ 真源三段全部早退，这一行是**惰性行**：
    //    · live2ddrag.lua:1333  `if actionTrigger.type == nil then return false`（动作不可触发）
    //    · live2ddrag.lua:689   `if not offsetX and not offsetY then return`（拖动不写）
    //    · live2ddrag.lua:662-663 `else _parameterUpdateFlag = false`（参数不写）
    //    ⇒ 游戏里点它/拖它**什么都不发生**，页面没有入口是**与真源一致**，不是缺陷。
    if ((type === null || type === undefined)
        && !(r.offset_x) && !(r.offset_y)
        && !(r.at && typeof r.at.target === 'number')) {
      return { ok: true, why: 'passive:typeless-inert', type, kind, draw };
    }
//    （视线/呼吸/物理每帧写，不靠点击）。由 verify_nodraw_param_is_param.js 核实
    //    ：C 组 121 行里 116 行是该模型真实参数名，其余 5 行 trim 后或本就不存在。
    if (r.param) {
      return { ok: true, why: 'passive:global-param-row', type, kind, draw };
    }
    // e) 纯占位（无 type / 无 action / 无 param / 无 state_sets）
    if (type === null || type === undefined) {
      return { ok: true, why: 'passive:empty-skeleton', type, kind, draw };
    }
    return { ok: false, why: 'no-draw-and-not-passive', type, kind, draw };
  }

  // 环节 1：draw 是否在 HitAreas
  const ha = hitAreasFor(sk);
  if (!ha.has(draw)) {
    // 拆两类：模型里根本没有这块（数据多余项） vs 模型有但没登记 HitAreas（可能漏配）
    const mn = moc3NamesFor(sk);
    const inMoc3 = mn ? mn.has(draw) : null;
    if (!inMoc3) {
      // 模型里根本没有这个名字 ⇒ 数据多余项（游戏里也点不到）
      return { ok: false, why: 'draw-not-in-moc3-at-all', type, kind, draw };
    }
    // 在 moc3 里但不在 HitAreas —— 实测 6 行，全部是「draw 字段被填成了**参数名/网格名**」
    //   dafeng_6/ParamDragX1,ParamDragY1  shuixinghao_2/ParamBox
    //   yilishabai_6/ArtMesh297,298,299（kind=drag, param=ParamELLegR*Z）
    // ⇒ 它们不是交互区名，是导出时把 param/artMesh 名写进了 draw。
    //   若该行有 param ⇒ 属被动参数行（由物理/拖动通道按 param 处理）
    if (r.param) {
      return { ok: true, why: 'passive:draw-is-actually-param-name', type, kind, draw };
    }
    return { ok: false, why: 'draw-in-moc3-but-not-HitAreas(no-param)', type, kind, draw };
  }

  // 环节 3：找入口
  //   a) type=8 → **只走 dt8Down**（阴性对照时视为无入口）
  //      ⚠️ 不能落到下面的通用 kind='action' 分支 —— 那样阴性对照永远绿
  //         （实测踩到：type=8 的 kind 也是 'action'，会被通用分支救回）
  if (type === 8) {
    return NEGATE_D20
      ? { ok: false, why: 'type8-no-dt8Down(negative-control)', type, kind, draw }
      : { ok: true, why: 'dt8Down', type, kind, draw };
  }
  //   b) type=15 且 kind 非 action → __l2FireTrigger 的 t15 直通
  if (type === 15 && kind !== 'action') {
    return { ok: true, why: 't15-direct', type, kind, draw };
  }
  //   b1) **type==nil 且无 offset / 无 target ⇒ 惰性行**（有 draw 也一样）
  //      真源三段全部早退，点它/拖它都不产生效果：
  //      · :1333 `if actionTrigger.type == nil then return false`
  //      · :689  `if not offsetX and not offsetY then return`
  //      · :662-663 `else _parameterUpdateFlag = false`
  //      ⇒ 页面没有入口 = **与真源一致**。实测 2 行：guandao_2/TouchDrag1、xiafei_4/TouchDrag9
  //      （它们的 `param` 是真实 moc3 参数名，但**没有任何通道写它**）。
  if ((type === null || type === undefined)) {
    const _ox = (typeof r.offset_x === 'number') ? r.offset_x : 0;
    const _oy = (typeof r.offset_y === 'number') ? r.offset_y : 0;
    const _tg = (r.at && typeof r.at.target === 'number');
    if (_ox === 0 && _oy === 0 && !_tg && !r.action && !r.action_list) {
      return { ok: true, why: 'passive:typeless-inert', type, kind, draw };
    }
  }
  //   b2) type=7 LISTENER / type=13 WITH_PARAMETER_MOVE —— **不靠自身 draw 的点击入口**
  //      · type=7：真源 :1109-1112 的判据是 `_listenerTrigger`，**不是 `_active`** ⇒
  //        它由监听事件（参数/动作/idle 变化）驱动，不依赖"自己被点中"。
  //        state_sets / listener_data 由页面的 `_truthStateFor`（:5276-5310）与
  //        `_zoneStateFor`（:5594）按动作名/参数名写入 ⇒ 带 draw 也不说明需要点击入口。
  //      · type=13：真源 :1179-1206 是「按 `at.parameter` + `rate` 跟随」的从动行，
  //        自己没有独立入口（同 draw 的 drag/action 兄弟行提供可达性）。
  //      audit 实测：yuekechengii_3 的 TouchDrag6/7 各 2 行、beilaosenlin_2 的 TouchDrag11。
  if (type === 13) {
    // 从动行：只按 `at.parameter` + `rate` 跟随（真源 :1179-1206），不需要 state 表。
    if (!(r.at && r.at.parameter)) {
      return { ok: false, why: 'type13-without-at.parameter', type, kind, draw };
    }
    return { ok: true, why: 'passive:type13-follower', type, kind, draw };
  }
  if (type === 7) {
    const driven = (r.state_sets && Object.keys(r.state_sets).length)
      || (r.listener_data && r.listener_data.change);
    return driven
      ? { ok: true, why: 'passive:listener', type, kind, draw }
      : { ok: false, why: 'listener-no-state', type, kind, draw };
  }
  //   b3) **`type=2 + at.target`（无 action）⇒ 点击写目标**
  //      真源（live2ddrag.lua，逐字）：
  //      ```lua
  //      :1022 elseif slot1 == DRAG_CLICK_ACTION then
  //      :1023     if slot0:checkClickAction() then   ← :1413 位移<30 且 :1414 时长<0.5
  //      :470  elseif not slot0.actionTrigger.action then
  //      :474      slot7 = slot0.actionTrigger.target or nil
  //      :499      if slot7 then setTargetValue(slot7) end
  //      ```
  //      `down` 只决定**何时**触发（:1403 按下 / :1413 松开），不决定写不写。
  //      页面实现：onUp 的点击分支按 `at.target 数字 && !down && !circle && !action`
  //      调 `_applyDownTarget(row, true)`（2026-12-11 新增，index.html onUp 段）。
  //      audit 实测 5 行：pizibao_2 TouchDrag10/11/13/14、beilaosenlin_2 TouchDrag9。
  if (typeof (r.at && r.at.target) === 'number' && !r.action && !r.action_list
      && !(r.at && r.at.down) && !(r.at && r.at.circle)) {
    return { ok: true, why: 'click-write-target(onUp)', type, kind, draw };
  }
  //   c) ACTION_MAP → fireTrigger
  //      ⚠️ 2026-12-11 audit 指出：页面建表条件比「kind=action 且有 action」**更宽**
  //         （index.html:3065-3067）：at.down/at.circle + at.target 数字也会被收进去。
  //         原判据漏了这条 ⇒ mojiaduoer_3 4 行误报为 no-entry。
  if (kind === 'action' && (
        r.action || r.action_list || (r.relation && r.relation.map) ||
        (r.at && (r.at.down || r.at.circle) && typeof r.at.target === 'number')
      )) {
    return { ok: true, why: 'ACTION_MAP→fireTrigger', type, kind, draw };
  }
  //   d) DRAG_MAP（onDown 起拖）
  //      ⚠️ 2026-12-11 audit 指出：**`kind==='drag'` 不能当"可达"的证明** ——
  //         `kind` 正是被修的那个字段，用它证明修好 = 同义反复（AGENTS.md 6.5 禁止的形态）。
  //         ⇒ 本判据只能回答「**按页面当前的建表条件**，这行进不进得去」，
  //            它**不是**"用户真能拖"的独立证据。
  //         独立证据在 `verify_offset_drag_semantics.js`（真源 offset 非零）与
  //         `verify_three_consumers.js`（三个消费者计数不变）。
  //      页面建表条件（index.html:3337 改后）：
  //         `(kind==='drag' || dragable===true) && draw && param`
  if ((kind === 'drag' || r.dragable === true) && r.param) {
    return { ok: true, why: 'DRAG_MAP(按页面条件)', type, kind, draw };
  }
  if ((kind === 'drag' || r.dragable === true) && !r.param) {
    return { ok: false, why: 'drag-without-param', type, kind, draw };
  }
  //   f) kind='circle' → STATE_TOGGLES
  if (kind === 'circle') {
    return { ok: true, why: 'STATE_TOGGLES', type, kind, draw };
  }
  //   e) relation && relation.xy → relDown
  if (r.relation && r.relation.xy) {
    return { ok: true, why: 'relDown', type, kind, draw };
  }
  //   f) 其余：有 draw 但无入口
  return { ok: false, why: 'draw-ok-but-no-entry', type, kind, draw };
}

// ── 全库扫描
const bad = [];
const byWhy = {};
let total = 0;
for (const sk of Object.keys(MAP)) {
  for (const r of (MAP[sk] || [])) {
    total++;
    const v = judgeRow(sk, r);
    if (!v.ok) {
      bad.push({ sk, ...v });
      byWhy[v.why] = (byWhy[v.why] || 0) + 1;
    }
  }
}

console.log('=== 可达性普查 v2（逐行判据）===');
if (NEGATE_D20) console.log('⚠️ 阴性对照模式：已禁用 dt8Down 通道');
console.log(`总行数: ${total}`);
console.log(`不可达行数: ${bad.length}`);
console.log('');

console.log('--- 失败环节分布 ---');
for (const w of Object.keys(byWhy).sort()) console.log(`  ${w}: ${byWhy[w]} 行`);

if (bad.length) {
  console.log('\n--- 明细（按 skin 分组）---');
  const g = {};
  for (const b of bad) (g[b.sk] = g[b.sk] || []).push(b);
  for (const sk of Object.keys(g).sort()) {
    console.log(`\n${sk} (${g[sk].length})`);
    for (const b of g[sk].slice(0, 20)) {
      console.log(`  ${b.draw}  kind=${b.kind} type=${b.type}  why=${b.why}`);
    }
    if (g[sk].length > 20) console.log(`  ... 还有 ${g[sk].length - 20} 行`);
  }
}

// ── 阴性对照判定
console.log('\n=== 阴性对照 ===');
if (NEGATE_D20) {
  const t8bad = bad.filter(b => b.type === 8);
  if (t8bad.length > 0) {
    console.log(`✅ 关掉 dt8Down 后，type=8 有 ${t8bad.length} 行报不可达 ⇒ **判据有区分力**`);
    process.exit(0);
  } else {
    console.log('❌ 关掉 dt8Down 后 type=8 仍未报不可达 ⇒ 判据无效');
    process.exit(1);
  }
} else {
  const t8 = bad.filter(b => b.type === 8);
  console.log(`type=8 不可达行数: ${t8.length}（正常应为 0）`);
  console.log('\nVERDICT:', bad.length === 0 ? 'PASS（无不可达）' : `有 ${bad.length} 行不可达，见上`);
  process.exit(bad.length === 0 ? 0 : 1);
}
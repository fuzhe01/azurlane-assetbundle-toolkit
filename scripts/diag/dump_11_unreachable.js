#!/usr/bin/env node
/**
 * dump_11_unreachable.js — 把可达性普查中「非 draw-not-in-moc3」的剩余行完整字段倒出来
 *
 * 背景：2026-12-11 收尾时普查剩 35 行不可达，其中 24 行已定性为「数据多余项」
 * （draw 名在 moc3 里根本不存在）。剩下 11 行未归类：
 *   10 行 draw-ok-but-no-entry（draw 在 HitAreas 里，但按页面建表条件进不了任何入口）
 *    1 行 no-draw-and-not-passive（无 draw，且不属任何被动规则）
 *
 * 本脚本不重新判定，直接复用 audit_reachability.js 的 judgeRow 并 dump 原始 rec。
 *
 * 用法：
 *   node scripts/diag/dump_11_unreachable.js            # 全部残余行
 *   node scripts/diag/dump_11_unreachable.js <skin>     # 只看某皮肤
 *
 * 输出：.diag/unreachable11_fields.json + 终端摘要
 */
'use strict';
const fs = require('fs');
const path = require('path');
const { execFileSync } = require('child_process');

const ROOT = path.resolve(__dirname, '..', '..');
const MAP = JSON.parse(fs.readFileSync(path.join(ROOT, 'Output/gallery_v2/ship_l2d_map.json'), 'utf8'));

// 复用普查的判据：把 judgeRow 从 audit_reachability.js 抠出来不现实（它带副作用），
// 所以这里只按普查已知的三类 why 过滤，判定交给普查本身。
// ⇒ 用子进程跑普查，抓 --json 输出（若支持），否则用文本解析。
const SKIP_WHY = new Set(['draw-not-in-moc3-at-all']);

function runAudit() {
  try {
    // audit_reachability.js 没有 --json，走文本解析：靠固定的 "  <draw>  kind=.. type=..  why=.."
    // 与 "\n<skin> (n)" 分组行。
    const out = execFileSync(process.execPath, [path.join(__dirname, 'audit_reachability.js')], {
      encoding: 'utf8', maxBuffer: 64 * 1024 * 1024,
    });
    return { ok: true, text: out };
  } catch (e) {
    return { ok: false, text: (e.stdout || '') + (e.stderr || '') };
  }
}

function parse(text) {
  const rows = [];
  let skin = null;
  for (const line of text.split(/\r?\n/)) {
    const gm = line.match(/^(\S+) \((\d+)\)\s*$/);
    if (gm) { skin = gm[1]; continue; }
    const rm = line.match(/^\s{2}(\S*)\s+kind=(\S*)\s+type=(\S*)\s+why=(\S+)\s*$/);
    if (rm) rows.push({ skin, draw: rm[1], kind: rm[2], type: rm[3] === 'null' ? null : Number(rm[3]), why: rm[4] });
  }
  return rows;
}

function main() {
  const skinFilter = process.argv[2] || null;
  const { text } = runAudit();
  const all = parse(text);
  let rows = all.filter(r => !SKIP_WHY.has(r.why));
  if (skinFilter) rows = rows.filter(r => r.skin === skinFilter);

  // 回查原始 rec：MAP[skin] 是数组，按 draw 名唯一匹配
  const out = rows.map(r => {
    const arr = MAP[r.skin] || [];
    const hits = arr.map((rec, i) => ({ rec, i })).filter(x => String(x.rec.draw || '') === String(r.draw));
    return {
      skin: r.skin,
      draw: r.draw,
      why: r.why,
      kind: r.kind,
      type: r.type,
      matched: hits.length,
      recs: hits.map(h => ({ idx: h.i, ...h.rec })),
    };
  });

  const file = path.join(ROOT, '.diag', 'unreachable11_fields.json');
  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.writeFileSync(file, JSON.stringify(out, null, 1), 'utf8');

  console.log('=== 非 draw-not-in-moc3 的残余不可达行 ===');
  console.log('count =', out.length);
  for (const o of out) {
    console.log(`\n${o.skin} / ${o.draw}  why=${o.why}  kind=${o.kind}  type=${o.type}  matched=${o.matched}`);
    for (const rec of o.recs) {
      console.log('  rec = ' + JSON.stringify(rec));
    }
  }
  console.log('\nwritten ->', file);
}

main();
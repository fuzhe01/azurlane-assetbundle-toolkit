#!/usr/bin/env node
/**
 * siren_update.mjs — SIREN 更新助手（一条命令搞定「上游变了 → 画廊跟着变」）
 *
 * ## 背景
 * SIREN 已静态化接入画廊（`Output/gallery_v2/siren/`，与画廊同端口 8777）。
 * 静态化的代价是：**SIREN 源码改了必须重新 build**。
 * 本脚本把这个代价降到「一条命令」，并且**只在真有变化时才重建**。
 *
 * ## 做了什么
 * ```
 * ① 比对 SIREN 源码指纹（src/ scripts/ public/ package.json 的 mtime+size 哈希）
 * ② 与上次构建记录的指纹比较
 *    · 没变 → 直接退出（0 秒）
 *    · 变了 → 调 build_siren_static.mjs 重建，成功后写入新指纹
 * ③ --force 跳过指纹检查，强制重建
 * ```
 *
 * ## 用法
 * ```
 * node scripts/siren_update.mjs            # 有变化才重建
 * node scripts/siren_update.mjs --force    # 强制重建
 * node scripts/siren_update.mjs --status   # 只看状态，不重建
 * ```
 *
 * ## 什么时候需要跑
 * - 你改了 `.diag/ref_siren/SIREN-main/` 里的任何源码
 * - 上游 SIREN 更新后你覆盖了这个目录
 * - 模型目录 `models/` 有增删（如新烘焙了一个皮肤）
 *
 * ## 和 dev server 的关系
 * 如果只是想边改边看效果，可以临时起 dev server（`node node_modules/vite/bin/vite.js --port 5199`），
 * 它有 HMR。但**画廊里的入口永远指向静态站**（同端口），改完仍要跑本脚本。
 */
import { createHash } from 'node:crypto';
import { execSync } from 'node:child_process';
import {
  existsSync,
  readFileSync,
  readdirSync,
  statSync,
  writeFileSync,
} from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, '..');
const SIREN = resolve(ROOT, '.diag', 'ref_siren', 'SIREN-main');
const STAMP = resolve(ROOT, '.diag', 'siren_build_stamp.json');
const OUT = resolve(ROOT, 'Output', 'gallery_v2', 'siren');

const args = process.argv.slice(2);
const FORCE = args.includes('--force');
const STATUS_ONLY = args.includes('--status');

/** 递归收集目录下所有文件的 (相对路径, size, mtimeMs) */
function walk(dir, base = dir, acc = []) {
  if (!existsSync(dir)) return acc;
  for (const e of readdirSync(dir, { withFileTypes: true })) {
    const p = join(dir, e.name);
    if (e.isDirectory()) {
      // 跳过体积大且与构建无关的目录
      if (['node_modules', 'dist', '.tmp', 'models'].includes(e.name)) continue;
      walk(p, base, acc);
    } else {
      const st = statSync(p);
      acc.push([p.slice(base.length + 1), st.size, Math.floor(st.mtimeMs)]);
    }
  }
  return acc;
}

/** 源码指纹：src / scripts / public / package.json / vite.config.js */
function fingerprint() {
  const parts = [];
  for (const d of ['src', 'scripts', 'public']) {
    parts.push(...walk(join(SIREN, d)));
  }
  for (const f of ['package.json', 'vite.config.js', 'index.html']) {
    const p = join(SIREN, f);
    if (existsSync(p)) {
      const st = statSync(p);
      parts.push([f, st.size, Math.floor(st.mtimeMs)]);
    }
  }
  // models 目录只看「有哪些皮肤目录」，不看文件 mtime（烘焙产物大且不常改）
  const mdir = join(SIREN, 'models');
  if (existsSync(mdir)) {
    for (const ch of readdirSync(mdir, { withFileTypes: true })) {
      if (!ch.isDirectory()) continue;
      for (const sk of readdirSync(join(mdir, ch.name), { withFileTypes: true })) {
        if (sk.isDirectory()) parts.push(['models/' + ch.name + '/' + sk.name, 0, 0]);
      }
    }
  }
  parts.sort((a, b) => (a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : 0));
  const h = createHash('sha256');
  for (const [rel, size, mt] of parts) h.update(`${rel}|${size}|${mt}\n`);
  return { hash: h.digest('hex'), n: parts.length };
}

if (!existsSync(join(SIREN, 'package.json'))) {
  console.error('找不到 SIREN 工程:', SIREN);
  process.exit(1);
}

const cur = fingerprint();
let prev = null;
try {
  prev = JSON.parse(readFileSync(STAMP, 'utf8'));
} catch {}

console.log('SIREN 源码指纹:', cur.hash.slice(0, 16), '(' + cur.n + ' 个条目)');
console.log('上次构建    :', prev ? prev.hash.slice(0, 16) : '（无记录）');
console.log('产物存在    :', existsSync(join(OUT, 'index.html')) ? '是' : '否');

const changed = !prev || prev.hash !== cur.hash || !existsSync(join(OUT, 'index.html'));

if (STATUS_ONLY) {
  console.log('\n状态:', changed ? '需要重建' : '已是最新');
  process.exit(0);
}

if (!changed && !FORCE) {
  console.log('\n无需重建（源码未变）。要强制重建加 --force。');
  process.exit(0);
}

console.log('\n开始重建 …\n');
try {
  execSync('node scripts/build_siren_static.mjs', { cwd: ROOT, stdio: 'inherit' });
} catch (e) {
  console.error('\n重建失败，指纹未更新（下次仍会重试）');
  process.exit(1);
}

writeFileSync(STAMP, JSON.stringify({ hash: cur.hash, n: cur.n, at: new Date().toISOString() }, null, 2));
console.log('\n指纹已记录 →', STAMP);
console.log('完成。刷新画廊页面即可看到新的 SIREN。');

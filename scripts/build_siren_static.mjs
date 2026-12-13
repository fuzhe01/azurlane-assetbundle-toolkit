#!/usr/bin/env node
/**
 * build_siren_static.mjs — 把 SIREN 构建成可被画廊同端口托管的静态站
 *
 * ## 为什么需要
 * SIREN 原本是 Vite dev server 工程，依赖三个自定义中间件：
 *   serveModels()  /models/*     模型资产（manifest.json 实时扫描生成）
 *   catalogApi()   /api/catalog  清单（含 state 字段）
 *   serveProbes()  /probes/*     探针装载口
 * ⇒ 不能直接静态托管。
 *
 * 但实测（读源码）：
 * ```
 * 播放器运行时只请求两个路径：
 *   /api/catalog   → catalog 清单
 *   /models/*      → 模型资产
 * /api/device /api/job /api/extract 只在 PullDialog.vue（「从设备拉取」弹窗）
 * ⇒ 播放器本身不依赖 adb / extract
 * ```
 * 且 `App.vue:117,123` 的 `baked` 状态是**从 /models/manifest.json 实时算的**，
 * 不依赖 catalog 的 state 字段 ⇒ 静态 catalog.json 完全够用。
 *
 * ## 本脚本做什么
 * 1. 调 `scanModels()` 预生成 `manifest.json`（dev server 是实时扫描，这里落盘）
 * 2. 把 `models/` 复制/硬链到 `dist/models/`
 * 3. 复制 `catalog.json` 到 `dist/catalog.json`（vite build 已做）
 * 4. 产出 `dist/`，供画廊同端口托管
 *
 * ## 用法
 *   node scripts/build_siren_static.mjs
 *   node scripts/build_siren_static.mjs --out <目标目录>
 */
import { execSync } from 'node:child_process';
import {
  cpSync,
  existsSync,
  mkdirSync,
  readFileSync,
  rmSync,
  statSync,
  writeFileSync,
} from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, '..');
const SIREN = resolve(ROOT, '.diag', 'ref_siren', 'SIREN-main');

const args = process.argv.slice(2);
let OUT = join(ROOT, 'Output', 'gallery_v2', 'siren');
const oi = args.indexOf('--out');
if (oi >= 0 && args[oi + 1]) OUT = resolve(args[oi + 1]);

console.log('SIREN 源:', SIREN);
console.log('输出到  :', OUT);

if (!existsSync(join(SIREN, 'package.json'))) {
  console.error('找不到 SIREN 工程:', SIREN);
  process.exit(1);
}

// ── ① vite build ──
console.log('\n[1/4] vite build …');
const dist = join(SIREN, 'dist');
if (existsSync(dist)) rmSync(dist, { recursive: true, force: true });
/* 🔴 2026-12-13：必须传 `--base`。
   ## 为什么
   vite build 默认 `base: '/'`，产出的 index.html 里是**绝对路径**：
   ```html
   <script src="/libs/live2dcubismcore.min.js"></script>
   <script type="module" src="/assets/index-XXX.js"></script>
   ```
   但静态站挂在 `/gallery_v2/siren/` 下 ⇒ 浏览器请求 `/assets/...` 直接 404
   ⇒ Vue 挂载失败 ⇒ `#app` 为空（实测就是这样）。
   ## base 的值
   相对当前页面：`./` 让所有资源走 `./assets/...`。
   ⚠️ 不能用 `/gallery_v2/siren/` 写死 —— 那样换个部署路径就废了。
   ⚠️ 但 `assets.js` 里的 `/models/*` 和 `/catalog.json` 仍是绝对路径
      （它们由 `registerAssets` 管理，见 src/platform/assets.js），
      所以这里用 `./` 只解决 html 内联资源，模型路径另由 assets.js 处理。 */
execSync('node node_modules/vite/bin/vite.js build --outDir dist --base ./', {
  cwd: SIREN,
  stdio: 'inherit',
  env: { ...process.env, NODE_ENV: 'production' },
});
if (!existsSync(join(dist, 'index.html'))) {
  console.error('构建失败：dist/index.html 不存在');
  process.exit(1);
}

// ── ② 预生成 manifest.json ──
console.log('\n[2/4] 生成 manifest.json …');
const modelsMod = await import(
  'file:///' + join(SIREN, 'scripts', 'dev', 'models.js').replace(/\\/g, '/')
);
const models = modelsMod.scanModels();
console.log('  scanModels() →', models.length, '个模型');
/* 🔴 2026-12-13：url 必须改成**相对路径**。
   ## 为什么
   `scanModels()`（scripts/dev/models.js:89）产出的是绝对路径：
   ```
   url: `/models/${char.name}/${id}/${entry}`
   ```
   静态站挂在 `/gallery_v2/siren/` 下 ⇒ 浏览器请求 `/models/...`
   会打到 `http://127.0.0.1:8777/models/...` ⇒ 404 ⇒
   「加载失败: Network error.（/models/ougen/ougen_8/ougen_8.model3.json）」（实测）。
   ## 改法
   去掉前导 `/` 加 `./`，变成 `./models/...`，相对 index.html 解析。
   ⚠️ `assets.js` 里的 manifestUrl/catalogUrl 已同步改成 `./` 前缀，两者一致。 */
for (const m of models) {
  if (typeof m.url === 'string' && m.url.startsWith('/')) m.url = '.' + m.url;
}
const distModels = join(dist, 'models');
mkdirSync(distModels, { recursive: true });
writeFileSync(join(distModels, 'manifest.json'), JSON.stringify(models), 'utf8');
console.log('  已写', join(distModels, 'manifest.json'));

// ── ③ 复制 models/ ──
console.log('\n[3/4] 复制 models/ …');
const srcModels = join(SIREN, 'models');
if (existsSync(srcModels)) {
  cpSync(srcModels, distModels, { recursive: true });
  const n = execSync(`powershell -NoProfile -Command "(Get-ChildItem -Path '${distModels}' -Recurse -File | Measure-Object).Count"`)
    .toString().trim();
  console.log('  已复制，文件数:', n);
} else {
  console.log('  ⚠️ models/ 不存在，跳过（播放器将没有模型）');
}

// ── ④ 产出到画廊目录 ──
console.log('\n[4/4] 复制到画廊目录 …');
if (existsSync(OUT)) rmSync(OUT, { recursive: true, force: true });
mkdirSync(dirname(OUT), { recursive: true });
cpSync(dist, OUT, { recursive: true });

// 统计
let files = 0;
let bytes = 0;
const walk = (d) => {
  for (const e of execSync(`powershell -NoProfile -Command "Get-ChildItem -Path '${d}' -Recurse -File | ForEach-Object { $_.FullName + '|' + $_.Length }"`)
    .toString().trim().split('\n')) {
    if (!e.trim()) continue;
    const [p, s] = e.trim().split('|');
    files += 1;
    bytes += parseInt(s, 10) || 0;
  }
};
walk(OUT);
console.log('  完成:', files, '个文件,', (bytes / 1048576).toFixed(1), 'MB');
console.log('\n画廊访问路径: /gallery_v2/siren/index.html');

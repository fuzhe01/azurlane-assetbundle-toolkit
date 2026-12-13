#!/usr/bin/env node
/**
 * bake_ani_from_char.mjs — 用 SIREN 的 bakeSpine 处理 char/ 目录的双形态骨架
 *
 * ## 为什么不用 extract.js
 * `extract.js` 走 Live2D 路径（找 CubismMoc），遇到 char bundle 直接抛
 * 「未找到 CubismMoc 数据」。而 char 是 Spine 数据，要走 `spineBake.js` 的 `bakeSpine`。
 *
 * ## 结构对应关系（实测 suweiaitongmeng_3）
 * SIREN 原本的 spinepainting 布局：
 *   mainBundle = spinepainting/<name>          （SkeletonGraphic 预制体）
 *   resBundle  = spinepainting/<name>_res      （SkeletonDataAsset / .skel / .atlas / Texture2D）
 * char 目录布局：
 *   char/<name>  同时含 SkeletonData + .skel + .atlas + Texture2D(引用)
 *   painting/<name>_tex  含真正的贴图
 * ⇒ 把 char 同时当 mainBundle 和 resBundle 传（bakeSpine 的注释说
 *   「changeskin 转场类无 _res 依赖对时传 mainBundle 本身」），贴图另从 _tex 补。
 *
 * ## 用法
 *   node scripts/bake_ani_from_char.mjs <skin> <role> [--out DIR]
 *   例：node scripts/bake_ani_from_char.mjs suweiaitongmeng_3 suweiaitongmeng
 */
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import process from 'node:process';

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, '..');
const SIREN = resolve(ROOT, 'third_party', 'siren');
const BUNDLES = resolve(ROOT, 'files', 'AssetBundles');

const [skin, role] = process.argv.slice(2).filter((a) => !a.startsWith('--'));
if (!skin || !role) {
  console.error('用法: node scripts/bake_ani_from_char.mjs <skin> <role> [--out DIR]');
  process.exit(1);
}
const outIdx = process.argv.indexOf('--out');
const OUT = outIdx > 0 ? resolve(process.argv[outIdx + 1])
  : resolve(SIREN, 'models', role, skin);

const charPath = join(BUNDLES, 'char', skin);
const texPath = join(BUNDLES, 'painting', skin + '_tex');

console.log('skin :', skin);
console.log('role :', role);
console.log('char :', charPath, existsSync(charPath) ? 'OK' : '缺失');
console.log('tex  :', texPath, existsSync(texPath) ? 'OK' : '缺失');
console.log('out  :', OUT);
if (!existsSync(charPath)) {
  console.error('\nchar bundle 缺失，无法烘焙。');
  process.exit(1);
}

// 动态 import SIREN 的模块（ESM）
const { loadBundleFromBytes } = await import(
  'file:///' + resolve(SIREN, 'scripts', 'extract', 'bundle.js').replace(/\\/g, '/'));
const { bakeSpine } = await import(
  'file:///' + resolve(SIREN, 'scripts', 'extract', 'spineBake.js').replace(/\\/g, '/'));

// unityfs-js 要求精确大小的 Uint8Array（带池偏移的视图会取错）
const exact = (p) => {
  const b = readFileSync(p);
  return new Uint8Array(b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength));
};

console.log('\n加载 char bundle …');
const main = await loadBundleFromBytes(exact(charPath));
console.log('  TextAsset:', main.byClass('TextAsset').length);
console.log('  MonoBehaviour:', main.byClass('MonoBehaviour').length);
console.log('  Texture2D:', main.byClass('Texture2D').length);

// 贴图另从 _tex 取
let texBundle = null;
if (existsSync(texPath)) {
  console.log('\n加载 _tex bundle …');
  texBundle = await loadBundleFromBytes(exact(texPath));
  console.log('  Texture2D:', texBundle.byClass('Texture2D').length);
}

// sink：收集产物
const files = new Map();
const sink = (relPath, bytes) => {
  files.set(relPath, bytes);
  console.log('  +', relPath, bytes.length, 'B');
};

/* 🔴 2026-12-13：贴图编码必须照抄 SIREN 的 `makeEmitImage`（api.js:54-80）。
   ## 我第一版错在哪
   直接读 `obj.data` 得到 `data=0` —— 因为：
   · 我们的贴图是 **ASTC**（fmt=48）
   · ASTC 数据在 `.resS` 外部流里，unityfs-js 的 `obj.data` 不解码它
   · SIREN 对 ASTC 走专门分支：`decodeAstcRgba(tex, bundle.manager)` 解出 RGBA
   ## SIREN 的分流逻辑（api.js:57-78）
   ```js
   if (isAstcFormat(tex.textureFormat)) {
     const { width, height, rgba } = await decodeAstcRgba(tex, bundle.manager);
     return { name: `${info.name}.png`, bytes: pngEncode(rgba, width, height) };
   }
   return { name: ..., bytes: (await bundle.manager.exportFile(info, {type:'uint8Array'})).data.raw };
   ```
   ⇒ 直接把 `api.js` 的 `makeEmitImage` 拿过来用（它已导出？没有，自己复刻）。 */
const { isAstcFormat, decodeAstcRgba, readAstcRaw, packAstcTexture } = await import(
  'file:///' + resolve(SIREN, 'scripts', 'extract', 'texture.js').replace(/\\/g, '/'));
const { encodePng } = await import(
  'file:///' + resolve(SIREN, 'scripts', 'extract', 'png.js').replace(/\\/g, '/'));
const { toU8 } = await import(
  'file:///' + resolve(SIREN, 'scripts', 'extract', 'bytes.js').replace(/\\/g, '/'));

const emitImage = async (info, bundle) => {
  // 贴图优先从 _tex 拿（char 里的 Texture2D 是引用占位，data 为空）
  let src = info;
  if (texBundle) {
    const texs = texBundle.byClass('Texture2D');
    if (texs.length) src = texs[0];
  }
  const tex = src.object;
  console.log('  emitImage:', src.name, tex.width + 'x' + tex.height,
    'fmt=' + tex.textureFormat, 'ASTC=' + isAstcFormat(tex.textureFormat));

  if (isAstcFormat(tex.textureFormat)) {
    const { width, height, rgba } = await decodeAstcRgba(tex, texBundle.manager);
    console.log('    ASTC 解码:', width + 'x' + height, 'rgba=', rgba.length);
    return { name: src.name + '.png', bytes: encodePng(rgba, width, height) };
  }
  const exp = await texBundle.manager.exportFile(src, { type: 'uint8Array' });
  console.log('    非 ASTC，走 exportFile:', exp.data.raw.length);
  return { name: src.name + '.png', bytes: toU8(exp.data.raw) };
};

console.log('\n烘焙 …');
try {
  const meta = await bakeSpine(skin, main, main, skin, {
    sink,
    emitImage,
    onProgress: (pct, label) => console.log('  [' + pct + ']', label),
  });
  console.log('\nspine.json 元数据:');
  console.log(' ', JSON.stringify(meta, null, 2).slice(0, 800));
} catch (e) {
  console.error('\n烘焙失败:', e.message);
  console.error(e.stack?.split('\n').slice(0, 6).join('\n'));
  process.exit(1);
}

// 落盘
console.log('\n写盘 →', OUT);
mkdirSync(OUT, { recursive: true });
for (const [rel, bytes] of files) {
  const p = join(OUT, rel);
  mkdirSync(dirname(p), { recursive: true });
  writeFileSync(p, bytes);
  console.log('  ', rel, bytes.length, 'B');
}
console.log('\n完成。产物', files.size, '个文件。');

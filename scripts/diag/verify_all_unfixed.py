"""逐项实测：盘点出的「未修项」到底修了没有。不凭文档描述，读代码 + 跑验证。"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'


def read(rel):
    try:
        return io.open(os.path.join(ROOT, rel), encoding='utf-8', errors='replace').read()
    except OSError:
        return ''


items = []

# ── 1. palette①②③ 重言式（AUDIT_REJECT_FIX_zerocdp 记的未修）──
st = read('gallery_src/l2d_selftest.js')
has_cycle_probe = 'palette① cycle 后 core 里该参数真的变了' in st
has_reset_probe = 'palette② reset 后 core 里该参数真的回到 0' in st
has_core_pre = 'palette⓪ core 可读' in st
items.append(('palette①②③ 重言式 → 载荷判据', has_cycle_probe and has_reset_probe,
              'cycle/reset 载荷判据' if (has_cycle_probe and has_reset_probe) else '仍是重言式'))

# ── 2. fail-open ──
has_failopen_fix = 'coreReadableForWait' in st
items.append(('palette fail-open（core 坏时判绿）', has_failopen_fix and has_core_pre,
              'coreReadableForWait + palette⓪ 前置' if has_failopen_fix else '仍在'))

# ── 3. 断言集固定 ──
n_ok = len(re.findall(r"\bok\(\s*'", st))
has_skip = 'paletteSkip' in st
items.append(('断言集固定（null 时记 skip）', has_skip,
              '断言点 %d 个 + paletteSkip' % n_ok if has_skip else 'null 时断言消失'))

# ── 4. .bak 可 HTTP 下载 ──
gs = read('gallery_src/_gallery_server.py')
has_block = '_is_blocked' in gs and 'BLOCK_SUFFIX' in gs
has_head = 'def do_HEAD' in gs
has_call = bool(re.search(r'def do_GET[^\n]*\n(?:.*\n){0,8}?\s+if self\._is_blocked\(\)', gs))
items.append(('.bak 可 HTTP 下载', has_block and has_head and has_call,
              'BLOCK_SUFFIX + do_HEAD + do_GET 调用' if (has_block and has_head and has_call)
              else 'block=%s head=%s call=%s' % (has_block, has_head, has_call)))

# ── 5. __l2PaletteState 双份定义 / TDZ ──
idx = read('gallery_src/index.html')
n_def = len(re.findall(r'window\.__l2PaletteState\s*=\s*function', idx))
has_ref = '__L2PALETTE_REF' in idx
items.append(('__l2PaletteState 双份定义 + TDZ',
              n_def == 1 and has_ref,
              '定义 %d 处 + REF 桥接' % n_def if has_ref else '定义 %d 处，无桥接' % n_def))

# ── 6. 孤儿生成器 ──
up = read('scripts/update_pipeline.py')
orphans_wired = all(x in up for x in ['build_bgv_anchor', 'build_bgv_content_bbox',
                                      'build_face_names'])
items.append(('孤儿生成器接入', orphans_wired,
              '3 个真孤儿已接入' if orphans_wired else '未接入'))

# ── 7. build_cg_slots 产物路径 ──
cg_path_ok = "'index.json'" in up and 'build_cg_slots.py' in up
items.append(('build_cg_slots 产物路径', cg_path_ok,
              'index.json' if cg_path_ok else '仍指 cg_slots.json'))

# ── 8. execL 缺陷（record_known_unimpl 记的）──
has_execL_put = bool(re.search(r'execL\.put\s*\(', idx))
has_execL_call = bool(re.search(r'execL\s*\(\s*tgt', idx))
items.append(('execL 对象当函数调用（60 行 listener 不生效）',
              has_execL_put and not has_execL_call,
              'S810 已改 execL.put' if has_execL_put and not has_execL_call
              else 'put=%s 旧调用=%s' % (has_execL_put, has_execL_call)))

# ── 9. getModelRef 缺括号 ──
n_bad_gmr = len(re.findall(r'getModelRef:\s*\(\)\s*=>\s*window\.__l2ModelRef\s*,', idx))
items.append(('getModelRef 注入缺 ()', n_bad_gmr == 0,
              '已修（无裸引用）' if n_bad_gmr == 0 else '仍有 %d 处裸引用' % n_bad_gmr))

# ── 10. getParameterIndex 越界语义 ──
amb = read('gallery_src/l2d_ambient.js')
has_paramidx = '_paramIdx' in amb
bad_gte0 = len(re.findall(r'getParameterIndex\([^)]*\)\s*>=\s*0', amb + st))
items.append(('getParameterIndex 越界语义（>=0 判定失效）',
              has_paramidx and bad_gte0 == 0,
              '_paramIdx 已引入，裸 >=0 残留 %d' % bad_gte0))

# ── 11. summaryFn 类型检查 ──
hp = read('gallery_src/l2d_hud_panel.js')
has_typeof = "typeof summaryFn === 'function'" in hp
items.append(('summaryFn 缺类型检查（HUD 面板崩）', has_typeof,
              'typeof 检查 + try/catch' if has_typeof else '仍只判真值'))

# ── 12. 分屏线 V2S 口径 ──
sp = read('gallery_src/l2d_split.js')
bad_v2s = len(re.findall(r'\(vx \+ cux / 2\) \* ppu \* s', sp))
items.append(('分屏线 V2S 坐标系口径', bad_v2s == 0,
              '已改 (vx+_imW/2)*s' if bad_v2s == 0 else '仍 %d 处旧式' % bad_v2s))

# ── 13. view.set 渲染侧 TDZ ──
lines = idx.split('\n')
def_uvz = [i for i, l in enumerate(lines) if 'const _uvZ=' in l]
use_uvz = [i for i, l in enumerate(lines) if '_k=baseK*shS*z*_uvZ' in l]
tdz_ok = bool(def_uvz) and bool(use_uvz) and min(def_uvz) < min(use_uvz)
items.append(('view.set 渲染侧 TDZ', tdz_ok,
              '_uvZ L%d < _k L%d' % (min(def_uvz) + 1, min(use_uvz) + 1) if tdz_ok else 'TDZ 风险'))

print('=' * 92)
print('%-46s %-6s %s' % ('项', '状态', '证据'))
print('=' * 92)
n_ok = 0
for name, ok, ev in items:
    print('%-46s %-6s %s' % (name, '✅' if ok else '❌', ev))
    if ok:
        n_ok += 1
print('=' * 92)
print('通过 %d / %d' % (n_ok, len(items)))
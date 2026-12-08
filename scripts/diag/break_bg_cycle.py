"""打破 bg_meta ↔ bg_char_flags 的循环依赖（临时）。

## 循环
`build_bg_meta.py` 需要 `inputs/gamecfg/bg_char_flags.json`
`publish_bg_char_flags.py` 的 `gate()` 需要 `Output/gallery_v2/bg_meta.json`

## 正本都在
`annotations/bg_char_labels.json`（34.5KB，1305 张场景结论）
`annotations/bg_char_adjudications.json`（2.3KB，17 个 2 的裁定）

## 本脚本
只读正本 → 合并（裁定覆盖 2）→ 写 `bg_char_flags.json`（不跑那个需要 bg_meta 的 gate），
然后 `build_bg_meta` 就能过闸门产出 `bg_meta.json`，循环打破。
之后可以再跑一次正规的 `publish_bg_char_flags.py` 复核（那时 bg_meta 已存在）。
"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.environ.get('AL_ROOT') or r'D:\azurlane-assetbundle-toolkit'
LABELS = os.path.join(ROOT, 'annotations', 'bg_char_labels.json')
ADJ = os.path.join(ROOT, 'annotations', 'bg_char_adjudications.json')
OUT = os.path.join(ROOT, 'inputs', 'gamecfg', 'bg_char_flags.json')


def load(p):
    return json.load(io.open(p, encoding='utf-8'))


print('=== 读正本 ===')
lab = load(LABELS)
print(f'  bg_char_labels.json 顶层键: {sorted(lab.keys())[:8]}')
adj = load(ADJ)
print(f'  bg_char_adjudications.json 顶层键: {sorted(adj.keys())[:8]}')

# 找标注本体
# `bg_char_labels.json` 的结构：{'labels': {key: 0|1|None}, 'adjudications_from': ..., ...}
# `bg_char_adjudications.json` 的结构：{'cells': {key: {'v': 0|1, 'why': '...'}}}
cells = lab.get('labels') or lab.get('cells') or lab
if not isinstance(cells, dict):
    print('  ❌ 无法定位 labels')
    sys.exit(1)
print(f'  标注条数: {len(cells)}')

# 裁定覆盖：{key: {'v':..,'why':..}}
adjc = adj.get('cells') or {}
print(f'  裁定条数: {len(adjc)}')

merged = {}
# ═══ ⚠️ 先继承**现有** `bg_char_flags.json` 里已有的判定 ═══
# 为什么必须：`annotations/bg_char_labels.json` 只是**人工逐格标注**的正本（1305 条），
# 而盘上还有按目录规则判定的条目（`commonbg/*` 87 + `helpbg/*` 11 = 98 条），
# 它们不在人工标注里。若这里只从正本重建，就会把那些条目**覆盖掉**
# （实测踩到：`apply_dir_rule_bg.py --apply` 写入 98 条后，
#   跑 bg.meta 阶段被本脚本覆盖回 1288 条，`commonbg` 条数又变回 0）。
# ⇒ 等价数据源不该互相覆盖：正本优先，正本没有的保留现状。
_EXIST = os.path.join(ROOT, 'inputs', 'gamecfg', 'bg_char_flags.json')
if os.path.isfile(_EXIST):
    try:
        _ex = json.load(io.open(_EXIST, encoding='utf-8')).get('labels') or {}
        _inherited = 0
        for _k, _v in _ex.items():
            if _v in (0, 1):
                merged[_k] = int(_v)
                _inherited += 1
        print(f'  继承现有 bg_char_flags: {_inherited} 条')
    except Exception as _e:
        print(f'  ⚠️ 现有 bg_char_flags 读不出（{_e}）⇒ 只从正本重建')

for k, v in cells.items():
    merged[k] = v
n_adj = 0
for k, v in adjc.items():
    if isinstance(v, dict):
        nv = v.get('v')
    else:
        nv = v
    if nv is None:
        continue
    merged[k] = int(nv)
    n_adj += 1
print(f'  裁定覆盖 {n_adj} 条')

# 值域检查（None = 未判定，必须显式报出来）
# ⚠️ 还要剔除「标注里有但盘上已不存在的键」：
#     `build_bg_meta.py:581` 要求 `len(marked) == len(cf['labels'])`，
#     而 `marked` = 索引里带 has_char 的场景图（它们必须真实存在于 Raw）。
#     陈旧键会让等式不成立 ⇒ 必须先按 Raw 实际文件名过滤。
RAW = os.path.join(ROOT, 'Output', 'Raw')
on_disk = set()
if os.path.isdir(RAW):
    for d in os.listdir(RAW):
        p = os.path.join(RAW, d)
        if not os.path.isdir(p):
            continue
        for f in os.listdir(p):
            if f.endswith('.png'):
                on_disk.add(f'{d}/{f[:-4]}')
print(f'  Raw 盘上 png: {len(on_disk)}')

stale = [k for k in merged if k not in on_disk]
if stale:
    print(f'  剔除陈旧键 {len(stale)} 条（标注里有、盘上已无）: {stale[:8]}')
    for k in stale:
        merged.pop(k, None)

vals = set(merged.values())
print(f'  合并后条数: {len(merged)}   值域: {vals}')
bad = {k: v for k, v in merged.items() if v not in (0, 1)}
if bad:
    print(f'  ❌ 仍有 {len(bad)} 条未收敛: {list(bad.items())[:8]}')
    sys.exit(1)

n_has = sum(1 for v in merged.values() if v == 1)
print(f'  有角色 {n_has} / 无角色 {len(merged) - n_has} '
      f'({n_has / max(1, len(merged)) * 100:.1f}%)')

os.makedirs(os.path.dirname(OUT), exist_ok=True)
# ⚠️ `build_bg_meta.py:581` 读的是 `cf['labels']`（不是扁平字典）
# ⇒ 必须包一层 {'labels': {...}}，否则 KeyError。
# 同时保留 provenance 字段（`publish_bg_char_flags.py` 产物的形状），便于复核。
payload = {
    'schema': 'bg_char_flags/v1',
    'note': ('由 scripts/diag/break_bg_cycle.py 从 annotations/bg_char_labels.json '
             '+ annotations/bg_char_adjudications.json 合并生成'
             '（打破 bg_meta ↔ bg_char_flags 循环依赖）。'
             '正规路径是 scripts/publish_bg_char_flags.py --from-annotations，'
             '但它的 gate() 需要 bg_meta.json，故先由本脚本生成，之后可再跑正规脚本复核。'),
    # ⚠️ `build_bg_meta.py:582` 读的是 `cf['counts']['has']`（键名是 `has` 不是 `has_char`）
    'counts': {'rows': len(merged), 'has': n_has, 'no': len(merged) - n_has},
    'labels': merged,
}
io.open(OUT, 'w', encoding='utf-8', newline='\n').write(
    json.dumps(payload, ensure_ascii=False, indent=1))
print(f'\n[WRITE] {OUT}（{os.path.getsize(OUT)} 字节）')
print("  形状: {'schema','note','labels'}（build_bg_meta 读 cf['labels']）")
print('⇒ 现在可以跑 build_bg_meta.py 了（它会读这个文件）')

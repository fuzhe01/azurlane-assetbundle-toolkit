"""直接给现有 bgVariants 补 refSize（索引已合并过，重跑 merge 无效）。

## 背景
`merge_n_variants.py` 只在「索引里还有独立 _n 皮肤」时工作。
上次合并后 `_n` 已并入 `bgVariants`，再跑就没有可合并对象了（bgVariants=0 是因为
它把已有的 bgVariants 也当成了新的 0 计数）。

本脚本**幂等**：遍历现有 bgVariants，按 base key 从 face_slots.json 的 `out` 取原图尺寸。
"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
import paths as P  # noqa: E402
ROOT = P.ROOT
IDX = os.path.join(ROOT, 'Output', 'gallery_v2', 'index.json')
SLOTS_P = os.path.join(ROOT, 'Output', 'Paintings_v2', 'face_slots.json')

slots = {}
if os.path.isfile(SLOTS_P):
    slots = json.load(io.open(SLOTS_P, encoding='utf-8'))
idx = json.load(io.open(IDX, encoding='utf-8'))

n_have = n_add = n_skip = 0
for sh in idx.get('ships') or []:
    for sk in (sh.get('skins') or []):
        bvs = sk.get('bgVariants')
        if not bvs:
            continue
        base = str(sk.get('key') or '')
        out = (slots.get(base) or {}).get('out')
        for bv in bvs:
            if bv.get('refSize'):
                n_have += 1
                continue
            if isinstance(out, list) and len(out) == 2:
                bv['refSize'] = [int(out[0]), int(out[1])]
                n_add += 1
            else:
                n_skip += 1

print(f'已有 refSize: {n_have}')
print(f'本次补上:   {n_add}')
print(f'无 out 跳过: {n_skip}')

if '--apply' in sys.argv:
    io.open(IDX, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(idx, ensure_ascii=False, separators=(',', ':')))
    js = os.path.join(ROOT, 'Output', 'gallery_v2', 'index.js')
    io.open(js, 'w', encoding='utf-8', newline='').write(
        'window.GALLERY=' + json.dumps(idx, ensure_ascii=False,
                                       separators=(',', ':')) + ';')
    print('[APPLY] index.json + index.js 已更新')
else:
    print('（预览，加 --apply 写盘）')
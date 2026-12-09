"""把 SIFT 求出的 X/X_n 变换接进索引（作为 `bgVariants` 的对齐参数）。

## 数据
`n_align_sift_full.json`（全量跑完）/ `n_align_sift.json`（8 对样本）
```
X_n 原图坐标 = X 原图坐标 * scale + (tx, ty)
scale≈1.0  angle≈0  ⇒ 纯平移
```

## 索引格式
每个有 `_n` 的主皮肤挂：
```json
"bgVariants": [{
  "key": "ougen_8_n",
  "image": "Paintings_v2/ougen_8_n.png",
  "label": "无背景版",
  "align": {"scale":1.0001, "tx":-364.1, "ty":-42.6, "ok":true}
}]
```
并从 `skins` 里摘掉独立的 `_n` 卡片。

## ⚠️ 页面必须按 align 参数显示 X_n
X_n 显示时，把它的画布按 (scale,tx,ty) 映射到 X 的坐标系：
```
s_n = s_x / scale
off_n = off_x - (tx,ty) * s_n_natural
```
这样两张图的**人物完全重合**（实测差 2.94/255）。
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
# 原图尺寸来源（`out` 字段 = 合成时的画布尺寸，即原图 natural 尺寸）
_slots_p = os.path.join(ROOT, 'Output', 'Paintings_v2', 'face_slots.json')
SLOTS = {}
if os.path.isfile(_slots_p):
    try:
        SLOTS = json.load(io.open(_slots_p, encoding='utf-8'))
    except Exception:
        SLOTS = {}


def load_align():
    """优先全量，退回样本。"""
    for n in ('n_align_sift_full.json', 'n_align_sift.json'):
        p = os.path.join(ROOT, '.diag', n)
        if os.path.isfile(p):
            d = json.load(io.open(p, encoding='utf-8'))
            if len(d) > 20 or n == 'n_align_sift.json':
                print(f'对齐数据: {n}（{len(d)} 对）')
                return d
    return {}


def main():
    align = load_align()
    idx = json.load(io.open(IDX, encoding='utf-8'))
    n_merge = 0
    n_noalign = 0
    tot_before = tot_after = 0
    for sh in idx.get('ships') or []:
        sks = sh.get('skins') or []
        tot_before += len(sks)
        bykey = {str(s.get('key')): s for s in sks}
        for nsk in [s for s in sks if str(s.get('key') or '').endswith('_n')]:
            nk = str(nsk['key'])
            base = nk[:-2]
            m = bykey.get(base)
            if m is None:
                continue
            a = align.get(base)
            bv = {
                'key': nk,
                'image': nsk.get('image'),
                'label': '无背景版',
            }
            if a and a.get('ok'):
                bv['align'] = {
                    'scale': a['scaleXn2X'],
                    'tx': a['tx'],
                    'ty': a['ty'],
                    'corr': a.get('inlierRatio', 0),
                }
            else:
                n_noalign += 1
            # ═══ 🔴 2026-12-08 补 refSize（原图 natural 尺寸）═══
            # ## 为什么必须有（用户实测发现「无背景版表情差分还是不对」）
            # 页面 `layoutPatch` 用 align 换算槽位时需要原图尺寸：
            # ```
            # px_n = (refW*px/100)*scale + tx) / nW * 100
            # ```
            # 没有 refSize ⇒ 换算分支进不去（`space='n-NO_ALIGN'`）
            # ⇒ 贴片沿用原图的百分比 ⇒ 无背景版上整个头部偏移（dy 差 32.85px 实测）
            # ## 从哪取
            # `face_slots.json` 的 `out` 字段就是原图尺寸（合成时记录的）
            try:
                _rs = (SLOTS.get(base) or {}).get('out')
                if isinstance(_rs, list) and len(_rs) == 2:
                    bv['refSize'] = [int(_rs[0]), int(_rs[1])]
            except Exception:
                pass
            m.setdefault('bgVariants', []).append(bv)
            n_merge += 1
        sh['skins'] = [s for s in sks
                       if not (str(s.get('key') or '').endswith('_n')
                               and str(s.get('key'))[:-2] in bykey)]
    tot_after = sum(len(sh.get('skins') or []) for sh in (idx.get('ships') or []))
    print(f'合并 {n_merge} 个 _n，其中无对齐参数 {n_noalign}')
    print(f'skins: {tot_before} → {tot_after}')
    if '--apply' not in sys.argv:
        print('\n（预览，未写盘）')
        return
    idx['counts']['skins'] = tot_after
    idx['counts']['bgVariants'] = n_merge
    idx['counts']['bgVariantsAligned'] = n_merge - n_noalign
    io.open(IDX, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(idx, ensure_ascii=False, separators=(',', ':')))
    print(f'[APPLY] skins={tot_after} bgVariants={n_merge} '
          f'aligned={n_merge - n_noalign}')
    # ⚠️ 必须同步 index.js（页面实际加载的是它 `window.GALLERY=...`）
    # 只改 index.json 会让页面读到旧数据（2026-12-08 踩到：按钮不出现）
    js = os.path.join(ROOT, 'Output', 'gallery_v2', 'index.js')
    io.open(js, 'w', encoding='utf-8', newline='').write(
        'window.GALLERY=' + json.dumps(idx, ensure_ascii=False,
                                       separators=(',', ':')) + ';')
    print(f'[APPLY] 已同步 index.js')


if __name__ == '__main__':
    main()
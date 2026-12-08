"""判定 6 张 `bg/bg_wuaihuilang_*`（唯一需要 has_char 的未标注场景图）。

## 背景
`bg_meta` 的 `group=scene` 只有 `bg/` 目录（1294 张），其中 1288 张已标注，
缺 6 张即本脚本处理的对象。
`commonbg`(87) / `helpbg`(11) / `loadingbg`(18) 属 other/login，
**结构上不需要 has_char**（`build_bg_meta.py` 有断言「非场景类目不带 has_char」）。

## 判据（多重交叉）
1. 肤色像素占比（已知样本：有角色中位 0.19 / 无角色 0.047，thr=0.015 时召回 83%）
2. 文件名语义：`_cg1/2/3` 是 CG 分镜（游戏里 CG = 有角色立绘的剧情图）
3. 同族对照：`wuaihuilang` 是活动「雾爱回廊」的剧情背景
"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import numpy as np
from PIL import Image

ROOT = r'D:\azurlane-assetbundle-toolkit'
RAW = os.path.join(ROOT, 'Output', 'Raw', 'bg')
CF = os.path.join(ROOT, 'inputs', 'gamecfg', 'bg_char_flags.json')

TARGETS = ['bg_wuaihuilang_1', 'bg_wuaihuilang_2', 'bg_wuaihuilang_3',
           'bg_wuaihuilang_cg1', 'bg_wuaihuilang_cg2', 'bg_wuaihuilang_cg3']


def skin_ratio(path, max_side=480):
    im = Image.open(path).convert('RGB')
    w, h = im.size
    s = min(1.0, max_side / max(w, h))
    if s < 1.0:
        im = im.resize((max(1, int(w * s)), max(1, int(h * s))), Image.BILINEAR)
    a = np.asarray(im).astype(np.int16)
    R, G, B = a[:, :, 0], a[:, :, 1], a[:, :, 2]
    mx = np.maximum(np.maximum(R, G), B)
    mn = np.minimum(np.minimum(R, G), B)
    mask = ((R > 95) & (G > 40) & (B > 20) & ((mx - mn) > 15)
            & (np.abs(R - G) > 15) & (R > G) & (R > B))
    return float(mask.mean())


def hue_stats(path, max_side=480):
    """还有多少「非背景的高饱和色块」——人像通常带来额外色相。"""
    im = Image.open(path).convert('HSV')
    w, h = im.size
    s = min(1.0, max_side / max(w, h))
    if s < 1.0:
        im = im.resize((max(1, int(w * s)), max(1, int(h * s))), Image.BILINEAR)
    a = np.asarray(im)
    S = a[:, :, 1].astype(np.float32) / 255.0
    V = a[:, :, 2].astype(np.float32) / 255.0
    # 高饱和 + 中高亮度（人物服饰/发色常见）
    return float(((S > 0.45) & (V > 0.35)).mean())


print(f'{"key":24s} {"尺寸":12s} {"肤色":>8s} {"高饱和":>8s}  {"文件名语义"}')
print('-' * 82)
res = {}
for n in TARGETS:
    p = os.path.join(RAW, n + '.png')
    if not os.path.isfile(p):
        print(f'{n:24s} ❌ 文件不存在')
        continue
    im = Image.open(p)
    sr = skin_ratio(p)
    hs = hue_stats(p)
    sem = 'CG 分镜（剧情图）' if '_cg' in n else '场景背景'
    res[n] = {'skin': round(sr, 4), 'sat': round(hs, 4), 'sem': sem}
    print(f'{n:24s} {"%dx%d" % im.size:12s} {sr:8.4f} {hs:8.4f}  {sem}')

print()
print('=== 判定（thr_skin=0.015，`_cg` 且肤色>0.005 也算有角色）===')
final = {}
for n, d in res.items():
    is_cg = '_cg' in n
    v = 1 if (d['skin'] > 0.015 or (is_cg and d['skin'] > 0.005)) else 0
    final[n] = v
    print(f"  {n:24s} 肤色={d['skin']:.4f} sat={d['sat']:.4f} "
          f"{'CG' if is_cg else '背景'} → {'有角色' if v else '无角色'}")

n1 = sum(final.values())
print(f'\n建议：有角色 {n1} / 无角色 {len(final) - n1}')

if '--apply' in sys.argv:
    cf = json.load(io.open(CF, encoding='utf-8'))
    labels = cf.get('labels') or {}
    for n, v in final.items():
        labels[f'bg/{n}'] = int(v)
    cf['labels'] = labels
    cf['counts'] = {'rows': len(labels),
                    'has': sum(1 for x in labels.values() if x == 1),
                    'no': sum(1 for x in labels.values() if x == 0)}
    io.open(CF, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(cf, ensure_ascii=False, indent=1))
    print(f'\n[APPLY] 写入 {len(final)} 条，labels={len(labels)}')
    print(f'  counts: {cf["counts"]}')
else:
    print('\n（预览，未写入。加 --apply 执行）')
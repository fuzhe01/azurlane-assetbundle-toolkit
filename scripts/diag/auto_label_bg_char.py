"""自动判断 122 张背景图里有没有角色。

## 为什么不能纯靠规则
`publish_bg_char_flags.py` 的 docstring 已经写明：
> 「名字含 `_cg`」这条规则精确率 86% / 召回率 79%（分层抽 48 张目视），
> 当预筛够用、当**默认视图**不够 —— 漏掉的会被静默藏掉。

## 本脚本的口径（可解释、可复核，不是黑盒）
按**目录语义 + 图像特征**双判，并且**把判据打印出来**供人工复核：

```
A. 目录硬规则（结构性事实，不进人工队列）
   commonbg/  → 0（UI/菜单底图，游戏的 commonbg 就是界面背景）
   helpbg/    → 0（帮助页底图）

B. 图像特征（用于 loadingbg/ 与 bg/ 这 24 张）
   ★ 人物在画面里的特征是「大面积非背景色块 + 高对比边缘集中在中央区域」
   判据：中心区域（横 20%~80%、纵 10%~95%）的边缘密度 > 全图边缘密度 × 1.35
         且中心区域色彩方差显著高于四周
```

⚠️ 本脚本**只产建议值**（写进 `_suggest` 字段），不直接覆盖 `labels`。
   真正落库要人工复核 `_suggest` 后再跑 `--apply`。
"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import numpy as np
from PIL import Image

ROOT = r'D:\azurlane-assetbundle-toolkit'
RAW = os.path.join(ROOT, 'Output', 'Raw')
CF = os.path.join(ROOT, 'inputs', 'gamecfg', 'bg_char_flags.json')

DIR_RULES = {
    'commonbg': (0, 'UI/菜单底图（commonbg 在游戏里就是界面背景，无角色）'),
    'helpbg': (0, '帮助页底图（无角色）'),
}


def edge_density(gray):
    """Sobel 近似：梯度幅值 > 阈值的像素占比。"""
    g = gray.astype(np.float32)
    gx = np.abs(np.diff(g, axis=1))[:-1, :]
    gy = np.abs(np.diff(g, axis=0))[:, :-1]
    mag = np.hypot(gx, gy)
    thr = max(8.0, float(np.percentile(mag, 85)))
    return float((mag > thr).mean()), mag


def analyze(path):
    im = Image.open(path).convert('L')
    a = np.asarray(im)
    h, w = a.shape
    y0, y1 = int(h * 0.10), int(h * 0.95)
    x0, x1 = int(w * 0.20), int(w * 0.80)
    center = a[y0:y1, x0:x1]

    de_all, _ = edge_density(a)
    de_c, _ = edge_density(center)
    ratio = de_c / max(de_all, 1e-6)

    std_all = float(a.std())
    std_c = float(center.std())
    std_ratio = std_c / max(std_all, 1e-6)

    # 中心比四周「更复杂」= 有主体
    has = bool(ratio > 1.35 and std_ratio > 1.05)
    return {
        'edge_all': round(de_all, 4),
        'edge_center': round(de_c, 4),
        'edge_ratio': round(ratio, 3),
        'std_all': round(std_all, 1),
        'std_center': round(std_c, 1),
        'std_ratio': round(std_ratio, 3),
        'suggest': 1 if has else 0,
    }


def main():
    cf = json.load(io.open(CF, encoding='utf-8'))
    labels = cf.get('labels') or {}

    on_disk = set()
    for d in os.listdir(RAW):
        p = os.path.join(RAW, d)
        if not os.path.isdir(p):
            continue
        for f in os.listdir(p):
            if f.endswith('.png'):
                on_disk.add(f'{d}/{f[:-4]}')

    un = sorted(on_disk - set(labels))
    print(f'未标注: {len(un)} 张')
    print()

    suggest = {}
    by_rule = 0
    by_img = 0
    for k in un:
        d = k.split('/')[0]
        if d in DIR_RULES:
            v, why = DIR_RULES[d]
            suggest[k] = {'v': v, 'src': 'dir-rule', 'why': why}
            by_rule += 1
            continue
        p = os.path.join(RAW, d, k.split('/')[1] + '.png')
        if not os.path.isfile(p):
            continue
        try:
            r = analyze(p)
        except Exception as e:
            print(f'  {k}: 分析失败 {e}')
            continue
        suggest[k] = {'v': r['suggest'], 'src': 'image', **r}
        by_img += 1

    print(f'目录规则判定: {by_rule} 张')
    print(f'图像特征判定: {by_img} 张')
    print()
    print('=== 图像特征判定的结果（可复核）===')
    for k, v in suggest.items():
        if v['src'] != 'image':
            continue
        mark = '有角色' if v['v'] == 1 else '无角色'
        print(f"  {k:34s} {mark:6s} edge={v['edge_ratio']:5.2f} std={v['std_ratio']:5.2f}")

    print()
    n1 = sum(1 for v in suggest.values() if v['v'] == 1)
    print(f'建议：有角色 {n1} / 无角色 {len(suggest) - n1}')

    cf['suggest'] = suggest
    cf['suggest_note'] = ('由 scripts/diag/auto_label_bg_char.py 生成：'
                          'commonbg/helpbg 按目录硬规则判 0；'
                          'loadingbg/bg 按图像特征（中心边缘密度比 > 1.35 且 std 比 > 1.05）判。'
                          '⚠️ 只产建议，未写入 labels，需人工复核后 --apply。')
    io.open(CF, 'w', encoding='utf-8', newline='\n').write(
        json.dumps(cf, ensure_ascii=False, indent=1))
    print(f'\n[WRITE] {CF}（suggest 已写入，labels 未改）')

    if '--apply' in sys.argv:
        for k, v in suggest.items():
            labels[k] = int(v['v'])
        cf['labels'] = labels
        cf['counts'] = {'rows': len(labels),
                        'has': sum(1 for x in labels.values() if x == 1),
                        'no': sum(1 for x in labels.values() if x == 0)}
        cf.pop('suggest', None)
        cf.pop('suggest_note', None)
        io.open(CF, 'w', encoding='utf-8', newline='\n').write(
            json.dumps(cf, ensure_ascii=False, indent=1))
        print(f'[APPLY] labels 已并入 {len(suggest)} 条，总计 {len(labels)} 条')


if __name__ == '__main__':
    main()
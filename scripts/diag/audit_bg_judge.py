"""判据体检：用**已知标注**做阳性/阴性对照，验证 auto_label 的判据有没有区分力。

## 为什么要这一步
AGENTS.md §6.5：「判据必须对**已知阳性样本**给出 PASS、对**已知阴性样本**给出 FAIL，
两条缺一 ⇒ 判据没有区分力。」

`auto_label_bg_char.py` 把 24 张全判成 0，这本身就可疑——
`loadingbg/login*` 在游戏里通常带立绘。

## 本脚本
拿 `bg_char_flags.labels` 里**已经人工标注**的样本（535 有 / 770 无），
按同一判据重算，看：
· 已知 =1 的样本，判据给出 1 的比例（召回率）
· 已知 =0 的样本，判据给出 0 的比例（精确率）
若召回率极低 ⇒ 判据无效，必须换判据或退回人工。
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


def edge_density(gray):
    g = gray.astype(np.float32)
    gx = np.abs(np.diff(g, axis=1))[:-1, :]
    gy = np.abs(np.diff(g, axis=0))[:, :-1]
    mag = np.hypot(gx, gy)
    thr = max(8.0, float(np.percentile(mag, 85)))
    return float((mag > thr).mean())


def feats(path):
    im = Image.open(path).convert('L')
    a = np.asarray(im)
    h, w = a.shape
    center = a[int(h * .10):int(h * .95), int(w * .20):int(w * .80)]
    de_all = edge_density(a)
    de_c = edge_density(center)
    return {
        'edge_ratio': de_c / max(de_all, 1e-6),
        'std_ratio': float(center.std()) / max(float(a.std()), 1e-6),
    }


def main():
    cf = json.load(io.open(CF, encoding='utf-8'))
    labels = cf.get('labels') or {}

    pos = [k for k, v in labels.items() if v == 1]
    neg = [k for k, v in labels.items() if v == 0]
    print(f'已知标注：有角色 {len(pos)} / 无角色 {len(neg)}')

    # 随机抽 80 + 80 做对照（够统计，又不至于跑太久）
    import random
    random.seed(42)
    pos_s = random.sample(pos, min(80, len(pos)))
    neg_s = random.sample(neg, min(80, len(neg)))

    def measure(keys):
        rows = []
        for k in keys:
            d, n = k.split('/')
            p = os.path.join(RAW, d, n + '.png')
            if not os.path.isfile(p):
                continue
            try:
                rows.append(feats(p))
            except Exception:
                pass
        return rows

    pra = measure(pos_s)
    nra = measure(neg_s)
    print(f'  实测样本：有角色 {len(pra)} / 无角色 {len(nra)}')

    for name, arr in (('有角色', pra), ('无角色', nra)):
        if not arr:
            continue
        er = [x['edge_ratio'] for x in arr]
        sr = [x['std_ratio'] for x in arr]
        print(f'  {name}: edge_ratio 中位 {np.median(er):.2f} '
              f'p25={np.percentile(er,25):.2f} p75={np.percentile(er,75):.2f} | '
              f'std_ratio 中位 {np.median(sr):.3f}')

    # 当前判据（edge>1.35 且 std>1.05）的召回/精确
    def judge(f):
        return 1 if (f['edge_ratio'] > 1.35 and f['std_ratio'] > 1.05) else 0

    tp = sum(1 for x in pra if judge(x) == 1)
    fp = sum(1 for x in nra if judge(x) == 1)
    fn = len(pra) - tp
    tn = len(nra) - fp
    rec = tp / max(1, len(pra))
    prec = tp / max(1, tp + fp)
    print()
    print('=== 当前判据（edge>1.35 且 std>1.05）===')
    print(f'  真阳 {tp} / 假阴 {fn} / 假阳 {fp} / 真阴 {tn}')
    print(f'  召回率 {rec * 100:.1f}%   精确率 {prec * 100:.1f}%')

    print()
    print('=== 判据结论 ===')
    if rec < 0.5:
        print(f'  ❌ 召回率 {rec * 100:.0f}% < 50% ⇒ 判据无效，不能自动标注')
        print('  ⇒ 这 122 张必须人工目视，或用更好的判据')
    elif prec < 0.7:
        print(f'  ⚠️ 精确率 {prec * 100:.0f}% < 70% ⇒ 会把无角色的误判成有角色')
    else:
        print(f'  ✅ 召回 {rec * 100:.0f}% / 精确 {prec * 100:.0f}% ⇒ 判据可用')


if __name__ == '__main__':
    main()
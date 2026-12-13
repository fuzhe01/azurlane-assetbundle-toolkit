import io, os, json, random
from collections import Counter

R = r'D:\azurlane-assetbundle-toolkit'
TMP = os.path.join(R, '.diag', 'reimport_all')
PROD = os.path.join(R, 'Output', 'Live2D')

def segtypes(root, sample_n=8):
    models = sorted(m for m in os.listdir(root) if os.path.isdir(os.path.join(root, m)))
    c = Counter()
    ok = bad = 0
    for m in random.sample(models, min(sample_n, len(models))):
        d = os.path.join(root, m, 'motions')
        if not os.path.isdir(d):
            bad += 1
            continue
        ok += 1
        for f in os.listdir(d):
            if not f.endswith('.motion3.json'):
                continue
            try:
                j = json.load(open(os.path.join(d, f), encoding='utf-8'))
            except Exception:
                continue
            for curve in j.get('Curves') or []:
                seg = curve.get('Segments') or []
                i = 0
                while i + 2 < len(seg):
                    t = seg[i+2]
                    if isinstance(t, (int, float)) and t in (0,1,2,3):
                        c[int(t)] += 1
                        i += 3
                        if int(t) == 1: i += 6
                        elif int(t) in (2,3): i += 1
                    else:
                        i += 2
    return len(models), ok, bad, dict(c)

print('=== 临时全库重导产物 ===')
n, ok, bad, c = segtypes(TMP)
print('  模型数:', n, ' 有motions/:', ok, ' 无:', bad)
print('  段类型(抽样8):', c)
print('  贝塞尔>0:', c.get(1,0)>0, ' 阶梯>0:', c.get(2,0)>0)

print()
print('=== 现有正式产物（对照）===')
n2, ok2, bad2, c2 = segtypes(PROD, 3)
print('  模型数:', n2, ' 段类型(抽样3):', c2)
print('  贝塞尔>0:', c2.get(1,0)>0, ' 阶梯>0:', c2.get(2,0)>0)

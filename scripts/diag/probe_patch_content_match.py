"""关键判据：贴片区域的**内容**在原图与无背景版里是否相同。

## 前三层验证都通过（位置/尺度/渲染），但它们只证明「贴片被摆到正确坐标」，
## 没证明「那个坐标在无背景版里的内容适合承载这张贴片」。

## 判据
取贴片区域（用 align 换算到 _n 坐标），比较：
  · A = 原图该区域的内容
  · N = 无背景版该区域的内容
若 A ≉ N ⇒ 无背景版该区域**内容变了**（背景被移除后露出别的东西）
          ⇒ 把 A 的贴片贴到 N 上必然出现可见补丁
"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = None
ROOT = r'D:\azurlane-assetbundle-toolkit'
PV = os.path.join(ROOT, 'Output', 'Paintings_v2')
slots = json.load(io.open(os.path.join(PV, 'face_slots.json'), encoding='utf-8'))
idx = json.load(io.open(os.path.join(ROOT, 'Output', 'gallery_v2', 'index.json'),
                        encoding='utf-8'))


def get_variant(key):
    for s in idx['ships']:
        for sk in (s.get('skins') or []):
            if str(sk.get('key')) == key:
                bv = (sk.get('bgVariants') or [None])[0]
                return bv
    return None


def run(key):
    rec = slots.get(key) or {}
    p = rec.get('slot_pct')
    bv = get_variant(key)
    if not p or not bv:
        print(f'{key}: 数据不全')
        return
    al = bv.get('align') or {}
    rs = bv.get('refSize')
    sc = al.get('scale', 1)
    tx, ty = al.get('tx', 0), al.get('ty', 0)

    a_p = os.path.join(PV, key + '.png')
    n_p = os.path.join(PV, key + '_n.png')
    f_p = os.path.join(PV, key + '_face1.png')
    if not all(os.path.isfile(x) for x in (a_p, n_p, f_p)):
        print(f'{key}: 缺文件')
        return

    ma = Image.open(a_p).convert('RGB')
    mn = Image.open(n_p).convert('RGB')
    fi = Image.open(f_p).convert('RGBA')
    Wa, Ha = ma.size
    Wn, Hn = mn.size
    rW, rH = (rs if rs else [Wa, Ha])

    # 原图槽位
    ax = int(round(Wa * p[0] / 100))
    ay = int(round(Ha * p[1] / 100))
    aw = int(round(Wa * p[2] / 100))
    ah = int(round(Ha * p[3] / 100))
    # 换算到 _n
    nx = int(round((rW * p[0] / 100) * sc + tx))
    ny = int(round((rH * p[1] / 100) * sc + ty))
    nw = int(round(rW * p[2] / 100 * sc))
    nh = int(round(rH * p[3] / 100 * sc))

    if not (0 <= nx and 0 <= ny and nx + nw <= Wn and ny + nh <= Hn):
        print(f'{key}: _n 越界')
        return

    A = np.asarray(ma.crop((ax, ay, ax + aw, ay + ah)).resize((128, 128), Image.LANCZOS),
                   dtype=np.float32)
    N = np.asarray(mn.crop((nx, ny, nx + nw, ny + nh)).resize((128, 128), Image.LANCZOS),
                   dtype=np.float32)
    P = np.asarray(fi.convert('RGB').resize((128, 128), Image.LANCZOS), dtype=np.float32)

    def mad(x, y):
        return float(np.abs(x - y).mean())

    def ncc(x, y):
        a = x.ravel() - x.mean()
        b = y.ravel() - y.mean()
        d = np.linalg.norm(a) * np.linalg.norm(b)
        return float((a @ b) / d) if d > 1e-6 else -1.0

    print(f'\n=== {key} ===')
    print(f'  原图 {Wa}x{Ha}  无背景 {Wn}x{Hn}')
    print(f'  原图槽位 ({ax},{ay}) {aw}x{ah}')
    print(f'  _n  槽位 ({nx},{ny}) {nw}x{nh}   (align sc={sc} tx={tx} ty={ty})')
    print(f'  贴片 {fi.size[0]}x{fi.size[1]}')
    print()
    print(f'  贴片 vs 原图该区域 : MAD={mad(P, A):6.2f}  NCC={ncc(P, A):+.4f}')
    print(f'  贴片 vs 无背景该区域: MAD={mad(P, N):6.2f}  NCC={ncc(P, N):+.4f}')
    print(f'  原图区域 vs 无背景区域: MAD={mad(A, N):6.2f}  NCC={ncc(A, N):+.4f}')
    print()
    if ncc(P, N) > 0.95 and ncc(P, A) > 0.95:
        print('  ⇒ 两图该区域内容一致，贴片通用')
    elif ncc(P, A) > 0.95 and ncc(P, N) < 0.9:
        print('  ⇒ ❗原图该区域与贴片一致，但无背景版该区域**内容不同**')
        print('     ⇒ 贴片是为原图裁的，贴到无背景版上会显形')


for k in ('ougen_8', '2b', 'missd', 'feiteliekaer_4'):
    run(k)

#!/usr/bin/env python3
"""反查：某个**方法名**归属于哪个类的 typedef（以及它的参数/同类方法）。

为什么（C4 取证的下一步）：
  · 官方 SDK 的 `CubismRaycaster` 只有字段
    `<Raycastables>k__BackingField` / `<RaycastablePrecisions>k__BackingField`，
    **没有** `RaycastDrawable`。
  · 但 md 里存在 `RaycastDrawable` 这个方法名 ⇒ 它是 Azur Lane 自写方法。
  · `CubismHitDrawable { Name }` 是自写类（源 `Assets\\Libraries\\Live2D\\...`），
    属于 `Live2D.Cubism.Framework`（不是官方的 `...Framework.Raycasting`）。

⇒ 找到「声明 `RaycastDrawable` 的类」= 找到游戏自己的射线实现。

做法（不猜布局，全部反查）：
  ① 方法名 → 池内 rel → 在 MethodDef 段里找到全部命中下标
  ② 对每个命中下标 mi，扫 TypeDef 段找「methodStart <= mi < methodStart + method_count」
     的 typedef → 那就是宿主类
  ③ 打印宿主类的完整字段/方法清单

段表（由 `md_resolve_v31.py` 三标尺校准确认）：
  字符串池  off=1120876   size=2375308
  TypeDef   off=14747916  size=1515536  stride=88   count=17222
  FieldDef  off=12756668  size=848664   stride=12   count=70722
  MethodDef off=4045124   size=5436540  stride=36   count=151015

用法:
  py -3 scripts/diag/md_owner_of_method.py --method RaycastDrawable
  py -3 scripts/diag/md_owner_of_method.py --method SetTouchParts --method GetTouchPart
"""
import sys
import re
import struct
import argparse
import collections

sys.stdout.reconfigure(encoding='utf-8')

MD = r'D:\Azur Lane Assets\files\il2cpp\Metadata\global-metadata.dat'
POOL_OFF, POOL_SIZE = 1120876, 2375308
TD_OFF, TD_STRIDE, TD_COUNT = 14747916, 88, 17222
FD_OFF, FD_STRIDE = 12756668, 12
MD_OFF, MD_STRIDE = 4045124, 36

P_FIELD_START, P_FIELD_COUNT = 8, 0
P_METHOD_START, P_METHOD_COUNT = 9, 1


def name_at(b, idx):
    off = POOL_OFF + idx
    if not (POOL_OFF <= off < POOL_OFF + POOL_SIZE):
        return None
    if off != POOL_OFF and b[off - 1] != 0:
        return None
    end = b.find(b'\x00', off, POOL_OFF + POOL_SIZE)
    if end < 0 or end - off > 250:
        return None
    try:
        return b[off:end].decode('utf-8')
    except Exception:
        return None


def rel_of(b, s):
    needle = s.encode()
    p = POOL_OFF
    while True:
        p = b.find(needle, p, POOL_OFF + POOL_SIZE)
        if p < 0:
            return None
        if (p == POOL_OFF or b[p - 1] == 0) and b[p + len(needle)] == 0:
            return p - POOL_OFF
        p += 1


def method_indices(b, mname):
    rel = rel_of(b, mname)
    if rel is None:
        return None, []
    pat = struct.pack('<i', rel)
    hits, p = [], 0
    while True:
        p = b.find(pat, p)
        if p < 0:
            break
        if MD_OFF <= p < MD_OFF + MD_STRIDE * 200000 and (p - MD_OFF) % MD_STRIDE == 0:
            hits.append((p - MD_OFF) // MD_STRIDE)
        p += 1
    return rel, hits


def td(b, k):
    p = TD_OFF + k * TD_STRIDE
    return list(struct.unpack_from('<17i', b, p)), list(struct.unpack_from('<8H', b, p + 68))


def fields_of(b, k):
    ints, shorts = td(b, k)
    out = []
    for i in range(shorts[P_FIELD_COUNT]):
        v = struct.unpack_from('<i', b, FD_OFF + (ints[P_FIELD_START] + i) * FD_STRIDE)[0]
        out.append(name_at(b, v) or '?')
    return out


def methods_of(b, k):
    ints, shorts = td(b, k)
    out = []
    for i in range(shorts[P_METHOD_COUNT]):
        v = struct.unpack_from('<i', b, MD_OFF + (ints[P_METHOD_START] + i) * MD_STRIDE)[0]
        out.append(name_at(b, v) or '?')
    return out


def class_name(b, k):
    ints, shorts = td(b, k)
    nm = name_at(b, ints[0]) or '?'
    ns = name_at(b, ints[1]) or ''
    return (f'{ns}.{nm}' if ns else nm), nm, ns


def owners_of(b, mi):
    """哪个 typedef 的方法区间包含方法下标 mi。"""
    out = []
    for k in range(TD_COUNT):
        ints, shorts = td(b, k)
        start = ints[P_METHOD_START]
        cnt = shorts[P_METHOD_COUNT]
        if start >= 0 and cnt > 0 and start <= mi < start + cnt:
            out.append((k, mi - start))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--md', default=MD)
    ap.add_argument('--method', dest='methods', action='append', required=True)
    a = ap.parse_args()
    b = open(a.md, 'rb').read()

    for mname in a.methods:
        print('\n' + '=' * 74)
        rel, mis = method_indices(b, mname)
        print(f'方法 "{mname}": rel={rel}  MethodDef 段内命中 {len(mis)} 处 {mis[:10]}')
        if not mis:
            continue
        seen = set()
        for mi in mis:
            for k, local in owners_of(b, mi):
                if k in seen:
                    continue
                seen.add(k)
                full, nm, ns = class_name(b, k)
                print(f'\n  ⇒ 宿主类 typedef#{k}  {full}   (方法在类内第 {local} 个)')
                fs = fields_of(b, k)
                ms = methods_of(b, k)
                print(f'    字段({len(fs)}): {fs}')
                print(f'    方法({len(ms)}): {ms}')
    return 0


if __name__ == '__main__':
    sys.exit(main())

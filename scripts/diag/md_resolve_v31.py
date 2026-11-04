#!/usr/bin/env python3
"""C4 定案：完整 dump Il2Cpp 类的字段+方法（v31 各段已全部反查确认）。

**为什么所有偏移都是反查来的、不是记的**（本轮因此翻车三次）：
  ① 按 Il2CppDumper v24 的 `Il2CppTypeDefinition` = 92 字节算 → v31 实测 **88**
     （少了 bitfield 那个 uint32）⇒ 脚本报"找不到数组"
  ② 按固定顺序读 8 个 ushort 当 count → `CubismRaycastable` 读出 field_count=0
     （它明明有 `Precision`，真相是 **shorts[0] 才是 field_count**）
  ③ 扫 stride 只到 48、且把「落在串中间」的偏移当合法 nameIndex
     → typedef 段被误判成 stride=8 的假象

**本轮确认的段表（每条都有反查证据）**
  字符串池   header#2   off=1120876   size=2375308
   TypeDef   header#19  off=14747916  size=1515536  stride=88   count=17222
   FieldDef  header#11  off=12756668  size=848664   stride=12   count=70722
   MethodDef header#5   off=4045124   size=5436540  stride=36   count=151015

  证据（已知答案 → 反查命中）：
   · 字段 `DragRateX/DragRateY/DampingTime/ResponseClick` →
     Field 下标 841/842/847/843（差值是 12 的倍数）
   · 字段 `Precision` → Field 下标 59862
   · 方法 `Raycast` → header#5 内 87 处引用，**差值众数 = 36**
   · 方法 `RaycastDrawable/RayIntersectMesh/LineExtentBoxIntersection` → 同段

**TypeDefinition 的载荷布局（用 `CubismRaycastable` 校准得出，不是照抄）**
  ints[0]=nameIndex  ints[1]=namespaceIndex  ints[8]=**fieldStart**
  ints[9]=**methodStart**  shorts[0]=**field_count**  shorts[1]=**method_count**

已得答案：
  `CubismHitDrawable`  → 命名空间 `Live2D.Cubism.Framework`，字段 **[Name]**

用法:
  py -3 scripts/diag/md_resolve_v31.py --calibrate
  py -3 scripts/diag/md_resolve_v31.py --class CubismHitDrawable
"""
import sys
import re
import struct
import argparse

sys.stdout.reconfigure(encoding='utf-8')

MD = r'D:\Azur Lane Assets\files\il2cpp\Metadata\global-metadata.dat'
POOL_OFF, POOL_SIZE = 1120876, 2375308
TD_OFF, TD_SIZE, TD_STRIDE = 14747916, 1515536, 88
FD_OFF, FD_SIZE, FD_STRIDE = 12756668, 848664, 12
MD_OFF, MD_SIZE, MD_STRIDE = 4045124, 5436540, 36

# 校准得出的载荷位置
P_FIELD_START, P_FIELD_COUNT = 8, 0
P_METHOD_START, P_METHOD_COUNT = 9, 1

IDENT = re.compile(r'^[A-Za-z_<][A-Za-z0-9_<>]*$')


def name_at(b, idx):
    off = POOL_OFF + idx
    if not (POOL_OFF <= off < POOL_OFF + POOL_SIZE):
        return None
    if off != POOL_OFF and b[off - 1] != 0:     # 必须指向串首
        return None
    end = b.find(b'\x00', off, POOL_OFF + POOL_SIZE)
    if end < 0 or end - off > 250:
        return None
    try:
        return b[off:end].decode('utf-8')
    except Exception:
        return None


def td_of(b, k):
    p = TD_OFF + k * TD_STRIDE
    ints = list(struct.unpack_from('<17i', b, p))
    shorts = list(struct.unpack_from('<8H', b, p + 68))
    return ints, shorts


def find_class(b, cls):
    """类名 → typedef 下标（字符串池独立偏移 + TypeDef 段内 nameIndex 等值扫描）。"""
    needle = cls.encode()
    rel = None
    p = POOL_OFF
    while True:
        p = b.find(needle, p, POOL_OFF + POOL_SIZE)
        if p < 0:
            return None, []
        if (p == POOL_OFF or b[p - 1] == 0) and b[p + len(needle)] == 0:
            rel = p - POOL_OFF
            break
        p += 1
    idxs = [k for k in range(TD_SIZE // TD_STRIDE)
            if struct.unpack_from('<i', b, TD_OFF + k * TD_STRIDE)[0] == rel]
    return rel, idxs


def field_names(b, start, cnt):
    if cnt <= 0 or cnt > 2000 or start < 0 or start + cnt > FD_SIZE // FD_STRIDE:
        return []
    out = []
    for k in range(cnt):
        v = struct.unpack_from('<i', b, FD_OFF + (start + k) * FD_STRIDE)[0]
        out.append(name_at(b, v) or f'<bad {v}>')
    return out


def method_names(b, start, cnt):
    if cnt <= 0 or cnt > 2000 or start < 0 or start + cnt > MD_SIZE // MD_STRIDE:
        return []
    out = []
    for k in range(cnt):
        v = struct.unpack_from('<i', b, MD_OFF + (start + k) * MD_STRIDE)[0]
        out.append(name_at(b, v) or f'<bad {v}>')
    return out


def dump(b, cls):
    rel, idxs = find_class(b, cls)
    print(f'\n=== {cls} ===  nameIndex rel={rel}  typedef 下标={idxs}')
    if not idxs:
        print('  ✗ 未找到')
        return None
    idx = idxs[0]
    ints, shorts = td_of(b, idx)
    ns = name_at(b, ints[1]) or ''
    base = ints[5]
    parent = name_at(b, base) if base >= 0 else None
    print(f'  命名空间 = {ns}')
    print(f'  父类     = {parent}')
    fs = field_names(b, ints[P_FIELD_START], shorts[P_FIELD_COUNT])
    ms = method_names(b, ints[P_METHOD_START], shorts[P_METHOD_COUNT])
    print(f'  字段({len(fs)}) = {fs}')
    print(f'  方法({len(ms)}) = {ms}')
    return {'cls': cls, 'ns': ns, 'parent': parent, 'fields': fs, 'methods': ms}


def calibrate(b):
    """三把标尺：三个已知答案的类，任一不过就停。"""
    print('【校准 1】CubismRaycastable → 期望字段 ["Precision"]')
    r1 = dump(b, 'CubismRaycastable')
    ok1 = bool(r1) and r1['fields'] == ['Precision']
    print(f'  {"✅" if ok1 else "❌"}')

    print('\n【校准 2】CubismDisplayInfoParameterName → 期望字段含 Name/DisplayName')
    r2 = dump(b, 'CubismDisplayInfoParameterName')
    ok2 = bool(r2) and set(r2['fields']) >= {'Name', 'DisplayName'}
    print(f'  {"✅" if ok2 else "❌"}')

    print('\n【校准 3】Live2dChar → 期望字段含 DragRateX/DragRateY/DampingTime/ResponseClick')
    r3 = dump(b, 'Live2dChar')
    need = {'DragRateX', 'DragRateY', 'DampingTime', 'ResponseClick'}
    ok3 = bool(r3) and need <= set(r3['fields'])
    print(f'  {"✅" if ok3 else "❌"}  （实际字段: {r3["fields"] if r3 else None}）')
    return ok1 and ok2 and ok3


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--md', default=MD)
    ap.add_argument('--class', dest='classes', action='append', default=None)
    ap.add_argument('--calibrate', action='store_true')
    a = ap.parse_args()
    b = open(a.md, 'rb').read()
    print(f'md size={len(b)}')
    print(f'段表: TD#{TD_OFF} stride={TD_STRIDE} | FD#{FD_OFF} stride={FD_STRIDE} | '
          f'MD#{MD_OFF} stride={MD_STRIDE}')

    print('\n' + '=' * 72)
    ok = calibrate(b)
    print(f'\n⇒ 三标尺全部通过: {"✅ 是" if ok else "❌ 否"}')
    if not ok:
        return 1

    for cls in (a.classes or []):
        print('\n' + '=' * 72)
        dump(b, cls)
    return 0


if __name__ == '__main__':
    sys.exit(main())

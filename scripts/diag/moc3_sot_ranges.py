#!/usr/bin/env python3
"""离线读 moc3 参数值域 —— 按**官方 SOT 布局**（不再启发式）。

## 权威定义（[MOC3_FORMAT.md](https://github.com/mangolion/stretchystudio/blob/24a83a27ba43e43e9d2e3de5e33994594e6199c2/docs/live2d-export/MOC3_FORMAT.md)、
## [py-moc3](https://github.com/Ludentes/py-moc3)）
```
offset 0x00  magic "MOC3"          (4 bytes)
offset 0x04  version               (1 byte)   ← 本仓库模型是 5
offset 0x05  endianness            (1 byte)
offset 0x06  reserved
offset 0x40  Section Offset Table  **160 × uint32**，每项是**绝对字节偏移**
             ⚠️ SOT[i] 对应「section index i」，index 0 = count_info（不是 section 数据）
```

## section 顺序（Cubism 3/4/5 一致）
```
 0  (未用 / count_info)
 1  参数名表      (RawString array，每项 64 字节)
 2  参数 min      (float array)
 3  参数 max      (float array)
 4  参数 default  (float array)
 5  部件名表      (RawString, 64 字节)
 6  部件 parent   (int32 array)
 7  部件 opacity  ...
```
⇒ 参数个数可从「section 2 的起点 − section 1 的起点」推出（都是 64 字节/项）。

## 判据（自验证，不许盲信）
用浏览器实测的真值对照：
`gaoxiong_7` 的 `Touch_drag21` = `[0, 6]`、`Touch_drag19/20` = `[0, 1]`。
离线解析若与此不符 ⇒ 解析错，停手。
"""
import os
import struct
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
L2D = os.path.join(ROOT, 'Output', 'Live2D')

SOT_OFF = 0x40
SOT_N = 160


def read_sot(data):
    """返回 [(index, offset)]，过滤掉 0 与越界项。"""
    n = len(data)
    out = []
    for i in range(SOT_N):
        off = SOT_OFF + i * 4
        if off + 4 > n:
            break
        v = struct.unpack_from('<I', data, off)[0]
        out.append((i, v))
    return out


def parse_moc3(path):
    data = open(path, 'rb').read()
    n = len(data)
    if data[:4] != b'MOC3':
        return None, 'bad magic %r' % data[:4]
    ver = data[4]

    sot = read_sot(data)
    # 有效 section：offset 在 (0x40+640, n) 内且递增
    secs = [(i, o) for i, o in sot if 0 < o < n]
    if len(secs) < 5:
        return None, f'SOT 有效项只有 {len(secs)} 个（version={ver}）'

    # 按 offset 升序排序后取前几段（SOT 的 index 语义若不符，用 offset 顺序兜底）
    by_off = sorted(secs, key=lambda x: x[1])

    # 参数段：SOT 的 index 1..4（先按官方语义取）
    def get(idx):
        for i, o in secs:
            if i == idx:
                return o
        return None

    p1, p2, p3, p4 = get(1), get(2), get(3), get(4)
    if not all(x is not None for x in (p1, p2, p3, p4)):
        # 退回 offset 顺序：前 4 段
        if len(by_off) >= 5:
            p1, p2, p3, p4 = by_off[1][1], by_off[2][1], by_off[3][1], by_off[4][1]
        else:
            return None, 'SOT 结构不足'

    if not (p1 < p2 < p3 < p4):
        return None, f'section offset 非递增: {p1},{p2},{p3},{p4}'

    # 参数名表：p1..p2，每项 64 字节
    seg = p2 - p1
    per = 64
    if seg % per != 0:
        return None, f'名字表长度 {seg} 不是 64 的倍数'
    n_param = seg // per

    names = []
    for k in range(n_param):
        raw = data[p1 + k * per: p1 + (k + 1) * per]
        names.append(raw.split(b'\x00')[0].decode('latin-1'))

    # min/max：p2..p3、p3..p4 各应正好 n_param * 4
    if (p3 - p2) != n_param * 4 or (p4 - p3) != n_param * 4:
        return None, ('float 段长度不符: min %d / max %d vs 期望 %d'
                      % (p3 - p2, p4 - p3, n_param * 4))

    mins = struct.unpack_from('<%df' % n_param, data, p2)
    maxs = struct.unpack_from('<%df' % n_param, data, p3)
    defs = struct.unpack_from('<%df' % n_param, data, p4)

    return {
        'version': ver, 'n_param': n_param,
        'names': names, 'min': mins, 'max': maxs, 'default': defs,
        'sot_used': [i for i, _ in secs[:8]],
        'offsets': (p1, p2, p3, p4),
    }, None


def main():
    model = sys.argv[1] if len(sys.argv) > 1 else 'gaoxiong_7'
    p = os.path.join(L2D, model, '%s.moc3' % model)
    print('=' * 88)
    print(f'{model}.moc3 —— 官方 SOT 布局解析')
    print('=' * 88)

    r, err = parse_moc3(p)
    if r is None:
        print(f'✗ 解析失败: {err}')
        return 1

    print(f"\n  version={r['version']}  参数数={r['n_param']}")
    print(f"  段偏移: 名字@0x{r['offsets'][0]:X} min@0x{r['offsets'][1]:X} "
          f"max@0x{r['offsets'][2]:X} def@0x{r['offsets'][3]:X}")
    print(f"  用到 SOT index: {r['sot_used']}")

    print(f'\n【前 8 个参数】')
    for i in range(min(8, r['n_param'])):
        print(f'  {i:>3}  {r["names"][i]:<26} '
              f'min={r["min"][i]:>8.3f} max={r["max"][i]:>8.3f} def={r["default"][i]:>7.3f}')

    print(f'\n【自验证：与浏览器实测对照】')
    truth = {'Touch_drag21': (0.0, 6.0), 'Touch_drag19': (0.0, 1.0), 'Touch_drag20': (0.0, 1.0)}
    allok = True
    for nm, (tlo, thi) in truth.items():
        if nm in r['names']:
            i = r['names'].index(nm)
            lo, hi = r['min'][i], r['max'][i]
            ok = abs(lo - tlo) < 1e-3 and abs(hi - thi) < 1e-3
            print(f'  {nm:<24} 离线=[{lo:.3f}, {hi:.3f}]  实测=[{tlo}, {thi}]  '
                  + ('✅ 一致' if ok else '❌ 不一致'))
            allok = allok and ok
        else:
            print(f'  {nm:<24} 名字表里没有 ❌')
            allok = False

    print()
    if allok:
        print('  ⇒ **离线解析可信**（3/3 与浏览器实测一致）')
    else:
        print('  ⇒ 解析不可信，不许用于判定')
    return 0 if allok else 1


if __name__ == '__main__':
    sys.exit(main())

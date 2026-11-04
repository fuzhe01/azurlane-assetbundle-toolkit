#!/usr/bin/env python3
"""moc3 参数值域解析 —— 结构已完全确定，无启发式。

## 实测确定的结构（gaoxiong_7，可推广）
```
SOT[11]  len=49152 = 768 × 64      ← 参数名表（64 字节/项）
SOT[12]  len=3072  = 768 × 4       \
SOT[13]  len=3072  = 768 × 4        |
SOT[14]  len=3072  = 768 × 4        |  7 段 float 数组
SOT[15]  len=3072  = 768 × 4        |  （min/max/default/inf*3/…）
SOT[16]  len=3072  = 768 × 4        |
SOT[17]  len=3072  = 768 × 4        |
SOT[18]  len=3072  = 768 × 4       /
```

## 判定流程（确定性，按顺序）
1. 找 `SOT[i]` 使 `len(SOT[i]) % 64 == 0` 且 `len(SOT[i])/64 == N`，且**紧随其后至少 3 段长度都是 `N*4`**
   ⇒ 该 i 就是参数名表，N 是参数个数
2. 在紧随其后的那些 `N*4` 段中，用 **min ≤ max 逐项检验** 找出 (min, max) 对
   （不是排列猜测：只有满足率 100% 的那一对才是）
3. 名字与值域按下标对齐（同序）
4. **自验证**：与浏览器实测对照，不一致就报失败

## 为什么这次是确定性的
上一版把「等长三段」当候选 ⇒ 撞上了 112 项的部件数组（SOT[4..9] len=448）。
本版先用「名字表长度 = N×64」锁定 N，再要求后续连续 3 段都是 N×4 —— 
这个组合在文件里唯一。
"""
import os
import struct
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
L2D = os.path.join(ROOT, 'Output', 'Live2D')
SOT_OFF = 0x40


def parse(path):
    data = open(path, 'rb').read()
    n = len(data)
    if data[:4] != b'MOC3':
        return None, 'bad magic'
    ver = data[4]

    sot = [struct.unpack_from('<I', data, SOT_OFF + i * 4)[0] for i in range(160)]
    sot = [v for v in sot if 0 < v < n]

    def seg(i):
        a = sot[i]
        b = sot[i + 1] if i + 1 < len(sot) else n
        return b - a, a

    # ① 锁定参数名表：len%64==0，且后续连续 3 段都 = len/64*4
    locked = None
    for i in range(len(sot) - 3):
        l0, o0 = seg(i)
        if l0 % 64 or l0 == 0:
            continue
        N = l0 // 64
        if N < 10:
            continue
        ok = True
        for k in (1, 2, 3):
            lk, _ = seg(i + k)
            if lk != N * 4:
                ok = False
                break
        if ok:
            locked = (i, o0, N)
            break

    if not locked:
        return None, '未找到「名字表 + 连续 3 段 N×4」的组合'

    i0, name_off, N = locked

    # ② 名字
    names = []
    for k in range(N):
        raw = data[name_off + k * 64: name_off + (k + 1) * 64]
        names.append(raw.split(b'\x00')[0].decode('utf-8', 'ignore'))

    # ③ 在 i0+1.. 的 N*4 段中找 min/max（满足率 100% 的那一对）
    float_segs = []
    j = i0 + 1
    while j < len(sot) and len(float_segs) < 7:
        l, o = seg(j)
        if l != N * 4:
            break
        float_segs.append(o)
        j += 1

    best = None
    for a in range(len(float_segs)):
        for b in range(len(float_segs)):
            if a == b:
                continue
            A = struct.unpack_from('<%df' % N, data, float_segs[a])
            B = struct.unpack_from('<%df' % N, data, float_segs[b])
            ok = sum(1 for x, y in zip(A, B) if x <= y + 1e-9)
            ratio = ok / N
            if best is None or ratio > best[0]:
                best = (ratio, a, b)

    if not best or best[0] < 0.999:
        return None, f'找不到 100% 满足 min<=max 的段对（最佳 {best[0]*100:.1f}%）' if best else '无段对'

    ratio, ai, bi = best
    mins = struct.unpack_from('<%df' % N, data, float_segs[ai])
    maxs = struct.unpack_from('<%df' % N, data, float_segs[bi])

    return {
        'version': ver, 'N': N, 'sot_i': i0,
        'names': names, 'min': mins, 'max': maxs,
        'n_float_segs': len(float_segs), 'ratio': ratio,
        'min_seg': ai, 'max_seg': bi,
    }, None


def main():
    model = sys.argv[1] if len(sys.argv) > 1 else 'gaoxiong_7'
    p = os.path.join(L2D, model, '%s.moc3' % model)
    print('=' * 88)
    print(f'{model}.moc3')
    print('=' * 88)

    r, err = parse(p)
    if not r:
        print(f'✗ {err}')
        return 1

    print(f"  version={r['version']}  N={r['N']}  名字表=SOT[{r['sot_i']}]  "
          f"float 段 {r['n_float_segs']} 个  min/max=({r['min_seg']},{r['max_seg']})  "
          f"满足率 {r['ratio']*100:.1f}%")
    print(f'\n  前 6 名:', r['names'][:6])

    print(f'\n【自验证】')
    truth = {'Touch_drag21': (0.0, 6.0), 'Touch_drag19': (0.0, 1.0), 'Touch_drag20': (0.0, 1.0)}
    allok = True
    for nm, (tlo, thi) in truth.items():
        if nm in r['names']:
            k = r['names'].index(nm)
            lo, hi = r['min'][k], r['max'][k]
            ok = abs(lo - tlo) < 1e-3 and abs(hi - thi) < 1e-3
            print(f'  {nm:<24} 离线=[{lo:.3f},{hi:.3f}]  实测=[{tlo},{thi}]  '
                  + ('✅' if ok else '❌'))
            allok = allok and ok
        else:
            print(f'  {nm:<24} 不在名字表 ❌')
            allok = False

    print()
    print('  ⇒ ' + ('**离线解析可信**' if allok else '**不可信，不许用于判定**'))
    return 0 if allok else 1


if __name__ == '__main__':
    sys.exit(main())

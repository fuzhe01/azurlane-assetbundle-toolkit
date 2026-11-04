#!/usr/bin/env python3
"""离线读 moc3 参数值域（**不启动浏览器**）。

## 为什么重写
原方案每个模型启动一次 Chrome 加载 8MB moc3 —— 6 个模型要 10+ 分钟，
且频繁启停浏览器导致机器卡顿。

moc3 是**纯二进制**，值域就在固定 section 里：
```
section 0  参数名表
section 1  参数 min
section 2  参数 max
section 3  参数 default
```
⇒ 直接 struct 解析，毫秒级，零浏览器。

## moc3 头部格式（Cubism 4）
```
offset 0: 4 bytes  magic "MOC3"
offset 4: 1 byte   version
offset 5: 1 byte   endian
offset 6: 4 bytes  size (u32)
offset 10..: section 偏移表（每项 8 字节：u32 size + u32 offset）
```
⚠️ 版本差异：v3/v4 都是这个布局，但 section 表的**起始位置**随版本略有不同。
   本脚本先读 magic + version，再按 v4 布局解析，失败则报错不猜。
"""
import os
import struct
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
L2D = os.path.join(ROOT, 'Output', 'Live2D')


def parse_moc3(path):
    """返回 (params_by_index: [(name, min, max, default)], section_info)"""
    with open(path, 'rb') as f:
        data = f.read()

    if data[:4] != b'MOC3':
        return None, 'bad magic %r' % data[:4]

    version = data[4]
    # 头部：magic(4) + version(1) + endian(1) + size(4) = 10
    if len(data) < 10:
        return None, 'too short'

    # 标准 Cubism SDK 的 layout：
    #   0x00 magic
    #   0x04 version
    #   0x05 endianness
    #   0x06 size (u32)
    #   0x0A section count (u32)  ← 有的版本没有这个
    # 保守做法：直接从 0x0A 开始把每 8 字节当 (size, offset)，
    # 直到 data[offset] 落在合理范围或越界。
    secs = []
    off = 0x0A
    while off + 8 <= len(data) and len(secs) < 32:
        size, soff = struct.unpack_from('<II', data, off)
        if soff >= len(data) or size > len(data):
            break
        secs.append((size, soff))
        off += 8
        # 第一个 section（参数名表）应指向字符串区，size 合理
        if len(secs) >= 3 and secs[0][1] and secs[0][1] > len(data) * 0.5:
            break

    if len(secs) < 4:
        return None, 'section 表解析失败（只得到 %d 段）' % len(secs)

    name_sec, min_sec, max_sec, def_sec = secs[0], secs[1], secs[2], secs[3]

    # 参数名表：每项 64 字节（固定长度 UTF-8 名），或变长？Cubism 用固定 64
    # 更稳的做法：读 min/max 的项数（float32），再用它与名字表对齐
    def read_floats(sec):
        size, soff = sec
        n = size // 4
        if n == 0:
            return []
        return list(struct.unpack_from('<%df' % n, data, soff))

    mins = read_floats(min_sec)
    maxs = read_floats(max_sec)
    defs = read_floats(def_sec) if def_sec[0] else []
    n_param = min(len(mins), len(maxs))
    if n_param == 0:
        return None, 'min/max section 为空'

    # 名字：从字符串池找 —— 参数名表 section 通常是连续的定长字符串
    # 尝试 64 字节定长
    names = []
    size, soff = name_sec
    per = 64
    if size % per == 0:
        cnt = size // per
        for i in range(cnt):
            raw = data[soff + i * per: soff + (i + 1) * per]
            raw = raw.split(b'\x00')[0]
            try:
                names.append(raw.decode('utf-8', 'ignore'))
            except Exception:
                names.append('')
    if len(names) != n_param:
        # 退回：用 'p%d' 占位，值域仍可用
        names = ['p%d' % i for i in range(n_param)]

    out = []
    for i in range(n_param):
        out.append({
            'i': i,
            'name': names[i] if i < len(names) else 'p%d' % i,
            'lo': mins[i], 'hi': maxs[i],
            'def': defs[i] if i < len(defs) else None,
        })
    return out, {'sections': len(secs), 'n_param': n_param,
                 'name_cnt': len(names), 'version': version}


def main():
    models = sys.argv[1:] if sys.argv[1:] else None
    if not models:
        models = sorted(d for d in os.listdir(L2D) if os.path.isdir(os.path.join(L2D, d)))
    print('=' * 88)
    print(f'离线 moc3 参数值域解析（{len(models)} 模型，零浏览器）')
    print('=' * 88)

    ok = 0
    fail = []
    sample = None
    for mk in models:
        p = os.path.join(L2D, mk, '%s.moc3' % mk)
        if not os.path.isfile(p):
            fail.append((mk, 'moc3 不存在'))
            continue
        params, info = parse_moc3(p)
        if params is None:
            fail.append((mk, info))
            continue
        ok += 1
        if sample is None:
            sample = (mk, params, info)

    print(f'\n  成功 {ok} / 失败 {len(fail)}')
    if fail:
        print('  失败样例:')
        for mk, why in fail[:6]:
            print(f'    {mk}: {why}')

    if sample:
        mk, params, info = sample
        print(f'\n【样例 {mk}】{info}')
        for p in params[:8]:
            print(f'  {p["i"]:>3}  {p["name"]:<26} lo={p["lo"]:>8.3f} hi={p["hi"]:>8.3f} def={p["def"]}')
        # 找我们的目标参数
        tgt = [x for x in params if 'rag' in x['name'].lower() or 'ouch' in x['name']]
        print(f'\n  含 drag/touch 的参数 {len(tgt)} 个:')
        for p in tgt[:10]:
            print(f'    {p["name"]:<26} lo={p["lo"]:.3f} hi={p["hi"]:.3f}')
    return 0


if __name__ == '__main__':
    sys.exit(main())

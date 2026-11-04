#!/usr/bin/env python3
"""全盘穷尽：live2d 目录 264 个包的**全部 TextAsset 名**（不只看 physics3）。

## 为什么重做

我此前说「源包里只有 physics3 一个 TextAsset」，那只是抽查了几个包。
用户指出「我们有游戏全部数据，怎么可能没有 .exp3」。

⇒ 必须**逐个包**列出全部 TextAsset 名，统计有没有 exp3 / expression 之类。

## 判据
- 出现含 `exp` 的 TextAsset ⇒ 表情定义在 TextAsset 里，可提取
- 全部只有 physics3 ⇒ 确认没有，需另找（比如另一个 AssetBundle 目录）

用法:
  py -3 scripts/diag/exp3_fullscan.py
"""
import os
import sys
import json
import collections

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'scripts'))
import paths as P

sys.stdout.reconfigure(encoding='utf-8')


def l2d_root():
    root = P.archive_root()
    if not root:
        raise SystemExit('✗ 找不到资产根目录')
    return os.path.join(root, 'files', 'AssetBundles', 'live2d')


def scan_textassets(bp):
    """只读 TextAsset，并**显式释放 env**。

    ⚠️ 2026-11-04 事故：全盘扫 264 个包（合计 2.85 GB，最大单包 37 MB）时，
       UnityPy 的 env 不释放内含 bundle 缓冲，逐包累积到整机内存耗尽，
       用户电脑卡死重启。
       UnityPy 1.25.4 的 Environment **没有 close/unload 方法**（实测 dir() 无相关成员），
       所以只能：① 每包处理完 del env + gc.collect()；② 每 N 包报一次可用内存，
       低于阈值主动停并给出续跑位置。
    """
    import gc
    import UnityPy
    UnityPy.config.FALLBACK_UNITY_VERSION = '2022.3.62f3'
    env = None
    try:
        env = UnityPy.load(bp)
        out = []
        for o in env.objects:
            if o.type.name != 'TextAsset':
                continue
            try:
                d = o.read()
                raw = getattr(d, 'm_Script', b'') or b''
                if isinstance(raw, str):
                    raw = raw.encode('utf-8', 'replace')
                out.append((getattr(d, 'm_Name', '') or '', len(raw), raw[:80]))
            except Exception:
                out.append(('<?>', -1, b''))
        return out
    finally:
        try:
            del env
        except Exception:
            pass
        gc.collect()


def free_gb():
    """可用物理内存（GB），用于内存闸门。"""
    try:
        import ctypes

        class MEMORYSTATUSEX(ctypes.Structure):
            _fields_ = [('dwLength', ctypes.c_ulong),
                        ('dwMemoryLoad', ctypes.c_ulong),
                        ('ullTotalPhys', ctypes.c_ulonglong),
                        ('ullAvailPhys', ctypes.c_ulonglong),
                        ('ullTotalPageFile', ctypes.c_ulonglong),
                        ('ullAvailPageFile', ctypes.c_ulonglong),
                        ('ullTotalVirtual', ctypes.c_ulonglong),
                        ('ullAvailVirtual', ctypes.c_ulonglong),
                        ('ullAvailExtendedVirtual', ctypes.c_ulonglong)]
        m = MEMORYSTATUSEX()
        m.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
        return m.ullAvailPhys / (1024 ** 3)
    except Exception:
        return -1.0


def main():
    root = l2d_root()
    models = sorted(os.listdir(root))
    print(f'live2d 目录 {len(models)} 个包')
    print('=' * 88)

    suffix = collections.Counter()
    interesting = []      # 含 exp/expression 的
    n_multi = 0
    MEM_FLOOR = 2.0       # 可用内存低于 2 GB 主动停（防整机卡死）
    for i, mk in enumerate(models, 1):
        bp = os.path.join(root, mk)
        if not os.path.isfile(bp):
            continue
        fg = free_gb()
        if 0 < fg < MEM_FLOOR:
            print(f'\n⛔ 可用内存 {fg:.2f} GB < {MEM_FLOOR} GB，主动停止（防整机卡死）')
            print(f'   已处理 {i-1}/{len(models)}，下次可从 {mk} 继续')
            break
        try:
            tas = scan_textassets(bp)
        except Exception as e:
            print(f'  {mk}: ✗ {e}')
            continue
        if len(tas) > 1:
            n_multi += 1
            print(f'  ★ {mk}: {len(tas)} 个 TextAsset')
            for name, sz, head in tas:
                print(f'      "{name}"  {sz} B  {head[:60]!r}')
        for name, sz, head in tas:
            # 按「扩展名后缀」归类
            base = name.split('.', 1)[-1] if '.' in name else '(无扩展名)'
            suffix[base] += 1
            if any(k in name.lower() for k in ('exp', 'expression')):
                interesting.append((mk, name, sz, head))
        if i % 40 == 0:
            print(f'  [{i}/{len(models)}] 后缀 {dict(suffix)}  可用 {fg:.2f} GB')

    print('\n' + '=' * 88)
    print('全部 TextAsset 后缀分布:')
    for k, v in suffix.most_common():
        print(f'  {k:<24}{v}')

    print(f'\n有多个 TextAsset 的包: {n_multi}')
    print(f'\n含 exp/expression 的 TextAsset: {len(interesting)}')
    for mk, name, sz, head in interesting[:15]:
        print(f'  {mk}: "{name}"  {sz} B')

    if not interesting:
        print('⇒ live2d 目录下**没有任何** exp/expression 类 TextAsset')

    with open(os.path.join(P.ROOT, '.diag', 'exp3_fullscan.json'), 'w', encoding='utf-8') as f:
        json.dump({'suffix': dict(suffix), 'interesting': interesting}, f, ensure_ascii=False, indent=1)
    print('\n已写入 .diag/exp3_fullscan.json')
    return 0


if __name__ == '__main__':
    sys.exit(main())

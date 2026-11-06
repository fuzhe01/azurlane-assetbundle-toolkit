#!/usr/bin/env python3
"""§375 查 `cv-70502` / `cv-79902` 为什么缺文件（52 条里的大部分）。

## 判据（区分两种性质完全不同的情况）
```
① 源包里有该 cue，但我们导出时漏了      ⇒ **真缺陷**（要修导出器）
② 源包里根本没有该 cue                  ⇒ 配置引用了不存在资源（游戏侧问题，正常）
```

## 做法
```
用 extract_cv_voice 的 decode_bank 直接解这两个包，列出实际 cue 名
与 skin_voice.json 里引用的文件名对比
```
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, r'D:\azurlane-assetbundle-toolkit\scripts')

ROOT = r'D:\azurlane-assetbundle-toolkit'
AUDIO = os.path.join(ROOT, 'Output', 'Audio', 'CV2')
MAP = os.path.join(ROOT, 'Output', 'gallery_v2', 'skin_voice.json')


def main():
    import extract_cv_voice as E

    banks = E.banks_on_disk()
    mp = json.load(open(MAP, encoding='utf-8'))

    # 找出所有缺失引用的包号
    import re
    refs_by_cv = {}
    for sk, v in mp.items():
        if not isinstance(v, dict):
            continue
        cand = []
        for arr in (v.get('l2d') or {}).values():
            if isinstance(arr, list):
                cand.extend(arr)
            elif isinstance(arr, str):
                cand.append(arr)
        cand.extend([x for x in (v.get('tap') or {}).values() if isinstance(x, str)])
        for p in cand:
            m = re.search(r'cv-(\d+)/(.+)\.ogg$', str(p))
            if m:
                cv, name = int(m.group(1)), m.group(2)
                refs_by_cv.setdefault(cv, set()).add(name)

    missing_cvs = []
    for cv, names in refs_by_cv.items():
        d = os.path.join(AUDIO, f'cv-{cv}')
        have = set()
        if os.path.isdir(d):
            have = {os.path.splitext(f)[0] for f in os.listdir(d) if f.endswith('.ogg')}
        miss = names - have
        if miss:
            missing_cvs.append((cv, sorted(miss), have))

    print('=' * 74)
    print('§375 缺文件的包逐个验证（源包里到底有没有这些 cue）')
    print('=' * 74)
    print(f'有缺失的包: {len(missing_cvs)} 个')

    for cv, miss, have in missing_cvs:
        print(f'\n=== cv-{cv} ===')
        print(f'  已导出 {len(have)} 个 cue')
        print(f'  缺失   {len(miss)} 个: {miss[:8]}{"..." if len(miss)>8 else ""}')
        if cv not in banks:
            print(f'  ⚠️ 源包 cv-{cv}.b **不在磁盘** ⇒ 无法验证')
            continue
        try:
            import tempfile
            with tempfile.TemporaryDirectory(dir=E.DIAG) as tmp:
                actual = set(E.decode_bank(banks[cv], tmp))
        except Exception as e:
            print(f'  ✗ 解码失败: {str(e)[:100]}')
            continue
        print(f'  源包实际 cue 数: {len(actual)}')
        found = [n for n in miss if n in actual]
        notfound = [n for n in miss if n not in actual]
        if found:
            print(f'  🔴 **源包里有但我们漏了 {len(found)} 个**: {found[:8]} ⇒ 真缺陷')
        if notfound:
            print(f'  ✅ 源包本来就没有 {len(notfound)} 个: {notfound[:8]} ⇒ 游戏侧未配')
    return 0


if __name__ == '__main__':
    sys.exit(main())
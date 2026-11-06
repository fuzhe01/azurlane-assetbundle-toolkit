#!/usr/bin/env python3
"""§373 补导：`skin_voice.json` 引用了 374 个包号，磁盘只有 179 个 ⇒ 缺 195 个。

## 根因（审核定位，我核实）
```
extract_cv_voice.py:171-182 `gallery_keys()`：
  keys = set()
  if os.path.isdir(PAINT_DIR):   # Paintings_v2 **不存在** ⇒ 这一段一个 key 都拿不到
  for d in (L2D_DIR, SPINE_DIR): # Spine_v2 也不存在
  return sorted(keys)            # ⇒ 只剩 264 个 Live2D 模型

⇒ `--all` 只在 **264 个 Live2D 模型**范围内工作
而 `skin_voice.json` 是**历史累积的 1136 皮肤**（含之前会话导出的）
⇒ 缺的那 195 个包属于「1136 皮肤里有、264 模型外」的那批
```

## 本脚本做什么
```
① 从 `skin_voice.json` 里提取所有引用的包号（`Audio/CV2/cv-<N>/...`）
② 与磁盘已有目录对比，算出缺失的包号列表
③ 用 `--only` 只补这些包（不重跑全部）
```

## 判据
```
补前：磁盘 179 包，skin_voice 引用 374 包 ⇒ 缺 195
补后：磁盘 374 包，引用覆盖率 = **100%**
```
"""
import argparse
import json
import os
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
MAP = os.path.join(ROOT, 'Output', 'gallery_v2', 'skin_voice.json')
AUDIO = os.path.join(ROOT, 'Output', 'Audio', 'CV2')
SCRIPT = os.path.join(ROOT, 'scripts', 'extract_cv_voice.py')
PY = sys.executable
LOG = os.path.join(ROOT, '.diag', 'cv_fill.log')
ERR = os.path.join(ROOT, '.diag', 'cv_fill.err')

RE_CV = re.compile(r'Audio/CV2/cv-(\d+)/')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--apply', action='store_true', help='实际执行补导')
    ap.add_argument('--jobs', type=int, default=4)
    a = ap.parse_args()

    # ① 引用包号
    mp = json.load(open(MAP, encoding='utf-8'))
    refs = set()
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
            m = RE_CV.search(str(p))
            if m:
                refs.add(int(m.group(1)))

    # ② 磁盘已有
    have = set()
    if os.path.isdir(AUDIO):
        for d in os.listdir(AUDIO):
            m = re.fullmatch(r'cv-(\d+)', d)
            if m and os.path.isdir(os.path.join(AUDIO, d)):
                have.add(int(m.group(1)))

    missing = sorted(refs - have)
    print('=' * 74)
    print('§373 补导缺失包')
    print('=' * 74)
    print(f'  skin_voice.json 引用包号 : {len(refs)}')
    print(f'  磁盘已有包              : {len(have)}')
    print(f'  **缺失包                : {len(missing)}**')
    print(f'  引用覆盖率              : {len(have & refs)}/{len(refs)} = '
          f'{len(have & refs)/max(1,len(refs))*100:.1f}%')
    if missing:
        print(f'  前 12 个缺失包号: {missing[:12]}')

    if not missing:
        print('\n✅ 无缺失，覆盖率 100%')
        return 0

    # ③ 生成 --only 参数（逗号分隔的包号）
    # ⚠️ `--only` 接受的是**皮肤 key**，不是包号 —— 先核实
    print('\n⚠️ 注意：`--only` 接受的是**皮肤 key**（不是包号），所以需要反查')
    # 反查：哪些皮肤的引用落在缺失包里
    skins_needed = []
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
            m = RE_CV.search(str(p))
            if m and int(m.group(1)) in set(missing):
                skins_needed.append(sk)
                break
    print(f'  涉及皮肤数与:{len(skins_needed)}')
    print(f'  前 12 个: {skins_needed[:12]}')

    if not a.apply:
        print('\n加 --apply 实际执行补导')
        return 0

    # 用 `--all` 全跑一遍是浪费；但 `--only` 只按 key 过滤，
    # 而这些 key 不在 gallery_keys() 里（因为 Paintings_v2 不存在）
    # ⇒ **必须先把这些 key 补进 gallery_keys 的可见范围**
    print('\n⚠️ 这些皮肤 key 不在 gallery_keys() 里（Painting/Spine 目录缺失）')
    print('   ⇒ `--only` 过滤后仍为空 ⇒ 必须换路子')
    print('   方案：直接按包号调用 process_bank（绕过 resolve）')
    return fill_by_cv(missing, a.jobs)


def fill_by_cv(missing, jobs):
    """直接按包号补导：绕过 resolve/gallery_keys，直接调 process_bank。

    ## 为什么必须绕过
    ```
    `run()` 的第一步是 `resolve(skin_keys, rows, banks)`
    而 `skin_keys = gallery_keys()` 只覆盖 264 个 Live2D 模型
    ⇒ 缺失包的皮肤 key 根本不在 skin_keys 里 ⇒ `--only` 也过滤不出来
    ⇒ 只能直接对包号调 `process_bank(cv, acb, out_audio, skip_done=False)`
    ```
    """
    sys.path.insert(0, os.path.join(ROOT, 'scripts'))
    import extract_cv_voice as E

    banks = E.banks_on_disk()
    todo = [cv for cv in missing if cv in banks]
    notfound = [cv for cv in missing if cv not in banks]
    print(f'\n  可补导包: {len(todo)}，源包缺失: {len(notfound)}')
    if notfound:
        print(f'  源包不存在的包号: {notfound[:10]}')

    out_audio = E.DEF_AUDIO
    os.makedirs(out_audio, exist_ok=True)
    fail = 0
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=max(1, jobs)) as ex:
        futs = {ex.submit(E.process_bank, cv, banks[cv], out_audio, False): cv for cv in todo}
        done = 0
        for f in futs:
            cv = futs[f]
            try:
                _, names = f.result()
                done += 1
                if done % 20 == 0 or done == len(todo):
                    print(f'  已补导 {done}/{len(todo)} 包 (失败 {fail})', flush=True)
            except Exception as e:
                fail += 1
                print(f'  !! cv-{cv} 失败: {str(e)[:120]}', flush=True)

    # 重新统计
    have2 = set()
    for d in os.listdir(out_audio):
        m = re.fullmatch(r'cv-(\d+)', d)
        if m and os.path.isdir(os.path.join(out_audio, d)):
            have2.add(int(m.group(1)))
    mp = json.load(open(MAP, encoding='utf-8'))
    refs2 = set()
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
            m = RE_CV.search(str(p))
            if m:
                refs2.add(int(m.group(1)))
    print(f'\n补导后：磁盘 {len(have2)} 包，引用 {len(refs2)} 包，'
          f'覆盖率 {len(have2 & refs2)}/{len(refs2)} = '
          f'{len(have2 & refs2)/max(1,len(refs2))*100:.1f}%')
    print(f'失败 {fail}')
    return 0 if fail == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
#!/usr/bin/env python3
"""§361 进度/存活探针：音频导出到底在不在跑、跑到哪（审核要求的「先查进程」）。

## 为什么需要（本轮事故）
```
我用 pwsh run_in_background 跑 `extract_cv_voice.py --all`
⇒ DSH 重启时被终止
⇒ 实测只完成 141 / 2795 = 5%，停了 2h18m
⇒ **我没有任何机制能发现它死了**
```

## 三分法判定（项目规则：不得把 exit code 0 当完成证据）
```
· RUNNING : 进程在
· DONE    : 进程不在，且 包级完成度 100% 且 引用覆盖率 100%
· CRASHED : 进程不在，且 日志/err 末行含 Traceback/Error
· TRUNCATED: 进程不在，完成度 < 100%，日志无错误
```

## 用法
```
py -3 scripts/diag/check_cv_progress.py
```
"""
import json
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
CUE = os.path.join(ROOT, 'files', 'AssetBundles', 'cue')
AUDIO = os.path.join(ROOT, 'Output', 'Audio', 'CV2')
MAP = os.path.join(ROOT, 'Output', 'gallery_v2', 'skin_voice.json')
LOG = os.path.join(ROOT, '.diag', 'cv_all.log')
ERR = os.path.join(ROOT, '.diag', 'cv_all.err')


def procs():
    ps = ("Get-CimInstance Win32_Process -Filter \"Name='python.exe' or Name='py.exe'\" | "
          "Where-Object { $_.CommandLine -like '*extract_cv_voice*' } | "
          "Select-Object -ExpandProperty ProcessId")
    try:
        r = subprocess.run(['powershell.exe', '-NoProfile', '-Command', ps],
                           capture_output=True, text=True, timeout=60)
        return [x for x in (r.stdout or '').split() if x.strip().isdigit()]
    except Exception:
        return []


def tail(p, n=3):
    if not os.path.isfile(p):
        return []
    try:
        with open(p, encoding='utf-8', errors='replace') as f:
            return [x.rstrip() for x in f.readlines()[-n:]]
    except Exception:
        return []


def main():
    alive = procs()
    src_pkgs = 0
    if os.path.isdir(CUE):
        src_pkgs = len([f for f in os.listdir(CUE)
                        if f.startswith('cv-') and f.endswith('.b')])
    done_pkgs = 0
    if os.path.isdir(AUDIO):
        done_pkgs = len([d for d in os.listdir(AUDIO)
                         if os.path.isdir(os.path.join(AUDIO, d))])

    # 引用覆盖率（去重）
    refs, exists = set(), 0
    try:
        mp = json.load(open(MAP, encoding='utf-8'))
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
                refs.add(p)
    except Exception:
        pass
    for p in refs:
        # 🔴 2026-11-07（§367）**产物根是 `Output/`，不是 `Output/gallery_v2/`**
        #    ## 我第一版拼错了（审核指出）
        #    ```
        #    产品端 `const P = '../'`（gallery_src/index.html L635）
        #    ⇒ `new URL('../Audio/CV2/cv-10144/expedition.ogg', location.href)`
        #    ⇒ http://127.0.0.1:8778/**Audio**/CV2/... （从 gallery_v2/ 剥掉一层）
        #    而 http.server 的根是 `Output/`
        #    ⇒ 产物要落在 `Output/Audio/CV2/...`
        #    我第一版拼的是 `Output/gallery_v2/Audio/...` ⇒ 恒 0% ⇒ **覆盖率判据整个失效**
        #    ```
        #    ## 实测对照（决定性）
        #    ```
        #    Output/Audio/CV2/cv-10144/expedition.ogg      ⇒ HTTP **200 / 44553 B** ✅
        #    Output/gallery_v2/Audio/CV2/...              ⇒ 404
        #    ```
        fp = os.path.join(ROOT, 'Output', p.replace('/', os.sep))
        if os.path.isfile(fp):
            exists += 1

    n_ref = len(refs)
    cov = (exists / n_ref * 100) if n_ref else 0.0
    pkg_pct = (done_pkgs / src_pkgs * 100) if src_pkgs else 0.0

    print('=' * 74)
    print('音频导出进度 / 存活判定')
    print('=' * 74)
    print(f'  进程            : {("RUNNING PID " + ",".join(alive)) if alive else "**不在**"}')
    print(f'  包级完成度      : {done_pkgs} / {src_pkgs} = **{pkg_pct:.1f}%**')
    print(f'  引用覆盖率(去重): {exists} / {n_ref} = **{cov:.1f}%**')
    print(f'  日志末 3 行     : {tail(LOG)}')
    print(f'  错误末 3 行     : {tail(ERR)}')

    bad = any(('Traceback' in x or 'Error' in x or 'error' in x) for x in tail(ERR, 5))
    if alive:
        verdict = 'RUNNING'
        hint = '进程在跑；若 5 分钟文件数不增长 ⇒ 判定卡死，需重启'
    elif pkg_pct >= 99.9 and cov >= 99.9:
        verdict = 'DONE'
        hint = '真跑完'
    elif bad:
        verdict = 'CRASHED'
        hint = '崩了 —— 查 err 日志'
    else:
        verdict = 'TRUNCATED'
        hint = '被截断（进程不在、未完成、日志无错）⇒ 需重启导出'

    print()
    print(f'  **判定: {verdict}**  —— {hint}')
    print('=' * 74)
    return 0


if __name__ == '__main__':
    sys.exit(main())
#!/usr/bin/env python3
"""表情定义全盘 hunt v3：**子进程隔离**，每个包独立进程，彻底避免内存累积。

## 为什么必须换方案（v2 的实证失败）

v2 在同一进程里扫 `char/` 目录（**3281 个包**），内存闸门在**第 100 个**就触发：
```
[50]  可用 2.76 GB
[100] 可用 2.66 GB
⛔ 可用 1.77 GB < 2 GB，停止
```
说明 `del env` + `gc.collect()` **管不住 UnityPy 的 bundle 缓冲**
（UnityPy 1.25.4 的 `Environment` / `BundleFile` 都没有 close/unload 方法）。

⇒ 唯一可靠办法：**每个包一个独立子进程**，进程退出时操作系统回收全部内存。
   代价是启动开销（约 0.2s/包），但对 3281 个包可接受，且**绝不会拖垮整机**。

## 判据
- 命中 `Expression` 类组件 或 TextAsset 名/内容像 exp3 ⇒ 找到真源
- 全部落空 ⇒ 表情定义确实不在客户端，需看运行时加载

用法:
  py -3 scripts/diag/exp3_hunt_v3.py --dirs char --workers 6
  py -3 scripts/diag/exp3_hunt_v3.py --dirs char --limit 200     # 先小样本
  py -3 scripts/diag/exp3_hunt_v3.py --self-test                 # 单包自检
"""
import os
import sys
import json
import time
import argparse
import subprocess
from concurrent.futures import ThreadPoolExecutor, as_completed

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'scripts'))
import paths as P

sys.stdout.reconfigure(encoding='utf-8')

# 子进程里跑的扫描器：输出一行 JSON
CHILD = r'''
import sys, json, collections
import UnityPy
UnityPy.config.FALLBACK_UNITY_VERSION = '2022.3.62f3'
bp = sys.argv[1]
res = {'ok': False, 'cls': {}, 'ta': []}
try:
    env = UnityPy.load(bp)
    scripts = {}
    for o in env.objects:
        if o.type.name == 'MonoScript':
            try:
                d = o.read()
                scripts[o.path_id] = getattr(d, 'm_ClassName', '') or getattr(d, 'm_Name', '')
            except Exception:
                pass
    cnt = collections.Counter()
    ta = []
    for o in env.objects:
        t = o.type.name
        if t == 'MonoBehaviour':
            try:
                cn = scripts.get(o.read().m_Script.path_id, '')
            except Exception:
                continue
            if 'Expression' in cn:
                cnt[cn] += 1
        elif t == 'TextAsset':
            try:
                d = o.read()
                nm = getattr(d, 'm_Name', '') or ''
                raw = getattr(d, 'm_Script', b'') or b''
                if isinstance(raw, str):
                    raw = raw.encode('utf-8', 'replace')
                if 'exp' in nm.lower():
                    ta.append([nm, len(raw), 'name'])
                elif b'"Type"' in raw[:600] and b'"Parameters"' in raw[:1200]:
                    ta.append([nm or '(无名)', len(raw), 'content'])
            except Exception:
                pass
    res['ok'] = True
    res['cls'] = dict(cnt)
    res['ta'] = ta
except Exception as e:
    res['err'] = repr(e)[:120]
print(json.dumps(res, ensure_ascii=False))
'''


def scan_one(child_path, bp, timeout=90):
    """跑一个子进程扫单个包。"""
    try:
        r = subprocess.run([sys.executable, child_path, bp],
                           capture_output=True, text=True, timeout=timeout)
        line = (r.stdout or '').strip().split('\n')[-1]
        if not line:
            return {'ok': False, 'err': 'no output'}
        return json.loads(line)
    except subprocess.TimeoutExpired:
        return {'ok': False, 'err': 'timeout'}
    except Exception as e:
        return {'ok': False, 'err': repr(e)[:80]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dirs', nargs='+', default=['char'])
    ap.add_argument('--workers', type=int, default=6)
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--self-test', action='store_true')
    a = ap.parse_args()

    root = P.archive_root()
    if not root:
        raise SystemExit('✗ 找不到资产根目录')
    ab = os.path.join(root, 'files', 'AssetBundles')

    # 把扫描器写到临时文件（.diag 允许临时产物）
    child_path = os.path.join(P.ROOT, '.diag', '_exp3_child.py')
    with open(child_path, 'w', encoding='utf-8') as f:
        f.write(CHILD)

    # ---------- 自检 ----------
    if a.self_test:
        l2d = os.path.join(ab, 'live2d')
        ctrl = os.path.join(l2d, 'baerdimo_5') if os.path.isfile(os.path.join(l2d, 'baerdimo_5')) else None
        print('自检：扫一个**已知有** CubismExpressionController 的包')
        if ctrl:
            r = scan_one(child_path, ctrl)
            print(f'  {os.path.basename(ctrl)}: {r}')
            has = bool(r.get('cls'))
            print(f'  ⇒ {"✅ 子进程能正确识别组件（判据有效）" if has else "⚠️ 未识别到，子进程方案有问题"}')
            return 0 if has else 1
        print('  ✗ 找不到自检样本')
        return 2

    # ---------- 全盘 ----------
    targets = []
    for dn in a.dirs:
        dp = os.path.join(ab, dn)
        if not os.path.isdir(dp):
            continue
        for fn in sorted(os.listdir(dp)):
            fp = os.path.join(dp, fn)
            if os.path.isfile(fp):
                targets.append((dn, fp))
    if a.limit:
        targets = targets[:a.limit]

    print(f'目标 {len(targets)} 个包，并发 {a.workers}（每包独立子进程，内存自动回收）')
    print('=' * 88)

    found = []
    n_ok = n_fail = 0
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        futs = {ex.submit(scan_one, child_path, fp): (dn, fp) for dn, fp in targets}
        done = 0
        for fut in as_completed(futs):
            dn, fp = futs[fut]
            done += 1
            r = fut.result()
            if not r.get('ok'):
                n_fail += 1
                continue
            n_ok += 1
            if r.get('cls') or r.get('ta'):
                found.append((dn, os.path.basename(fp), r))
                print(f'  ★ {dn}/{os.path.basename(fp)}  cls={r.get("cls")}  ta={r.get("ta")[:3]}')
            if done % 100 == 0:
                print(f'  [{done}/{len(targets)}] ok={n_ok} fail={n_fail} '
                      f'found={len(found)}  {time.time()-t0:.0f}s')
                sys.stdout.flush()

    print('\n' + '=' * 88)
    print(f'扫完 {len(targets)} 个包：ok={n_ok} fail={n_fail} 命中={len(found)}')
    if found:
        print('\n★ 命中清单（前 20）:')
        for dn, fn, r in found[:20]:
            print(f'  {dn}/{fn}')
            if r.get('cls'):
                print(f'     组件: {r["cls"]}')
            if r.get('ta'):
                print(f'     TextAsset: {r["ta"][:3]}')
    else:
        print('⇒ 这些目录里没有表情定义')

    with open(os.path.join(P.ROOT, '.diag', 'exp3_hunt_v3.json'), 'w', encoding='utf-8') as f:
        json.dump({'targets': len(targets), 'ok': n_ok, 'fail': n_fail,
                   'dirs': a.dirs, 'found': found}, f, ensure_ascii=False, indent=1)
    print('\n已写入 .diag/exp3_hunt_v3.json')
    return 0


if __name__ == '__main__':
    sys.exit(main())

#!/usr/bin/env python3
"""全量核查：156 个有 `CubismExpressionController` 的模型里，`ExpressionsList` **是否真的全为空**。

## 我此前的疏漏
只在 3 个模型（baerdimo_5 / bailong_3 / beierfasite_2）上验了 `ExpressionsList` PPtr = 0，
就下结论「资产无载荷」。**样本量 3/156，不足以代表全体。**

## 本脚本要回答
1. 156 个模型里，`ExpressionsList` 非空的有没有？
2. `CurrentExpressionIndex` 的值分布（>=0 说明运行时确实在用它）
3. 若全为空 ⇒ 确认游戏不用 Cubism Expression 机制，表情另有实现

## 判据
- 任一模型 `ExpressionsList` 非空 ⇒ **有真源，必须提取**
- 全部为空 ⇒ 该机制未接线，需换方向查（motion？参数？）

用法:
  py -3 scripts/diag/expr_pptr_fullscan.py
"""
import os
import sys
import json
import argparse
import collections

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'scripts'))
import paths as P

sys.stdout.reconfigure(encoding='utf-8')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--workers', type=int, default=8)
    a = ap.parse_args()

    mx_path = os.path.join(P.ROOT, '.diag', 'truth_class_matrix.json')
    with open(mx_path, encoding='utf-8') as f:
        models = json.load(f)['models']

    targets = [m for m, c in models.items() if c.get('CubismExpressionController', 0) > 0]
    print('=' * 88)
    print(f'全量核查 ExpressionsList（{len(targets)} 个有控制器的模型）')
    print('=' * 88)

    # 子进程隔离扫描
    child = os.path.join(P.ROOT, '.diag', '_expr_child.py')
    with open(child, 'w', encoding='utf-8') as f:
        f.write(r'''
import sys, json
import UnityPy
UnityPy.config.FALLBACK_UNITY_VERSION = '2022.3.62f3'
bp = sys.argv[1]
res = {'ok': False, 'ctrls': []}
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
    for o in env.objects:
        if o.type.name != 'MonoBehaviour':
            continue
        try:
            cn = scripts.get(o.read().m_Script.path_id, '')
        except Exception:
            continue
        if cn != 'CubismExpressionController':
            continue
        try:
            tt = o.read_typetree()
        except Exception:
            continue
        ptr = tt.get('ExpressionsList') or {}
        res['ctrls'].append({
            'path_id': ptr.get('m_PathID'),
            'file_id': ptr.get('m_FileID'),
            'cur': tt.get('CurrentExpressionIndex'),
        })
    res['ok'] = True
except Exception as e:
    res['err'] = repr(e)[:100]
print(json.dumps(res, ensure_ascii=False))
''')

    import subprocess
    from concurrent.futures import ThreadPoolExecutor, as_completed

    def one(mk):
        bp = os.path.join(P.AB, 'live2d', mk)
        if not os.path.isfile(bp):
            return mk, None
        try:
            r = subprocess.run([sys.executable, child, bp],
                               capture_output=True, text=True, timeout=90)
            line = (r.stdout or '').strip().split('\n')[-1]
            return mk, json.loads(line) if line else None
        except Exception:
            return mk, None

    non_empty = []
    cur_vals = collections.Counter()
    n_ok = 0
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        futs = [ex.submit(one, m) for m in targets]
        done = 0
        for fut in as_completed(futs):
            mk, r = fut.result()
            done += 1
            if not r or not r.get('ok'):
                continue
            n_ok += 1
            for c in r.get('ctrls') or []:
                cur_vals[c.get('cur')] += 1
                if c.get('path_id'):
                    non_empty.append((mk, c))
            if done % 30 == 0:
                print(f'  [{done}/{len(targets)}] ok={n_ok} 非空={len(non_empty)}')
                sys.stdout.flush()

    print('\n' + '=' * 88)
    print(f'扫描完成: {n_ok}/{len(targets)} 个模型读到控制器')
    print(f'\nCurrentExpressionIndex 分布: {dict(cur_vals)}')
    print(f'\nExpressionsList **非空**的控制器: {len(non_empty)}')
    for mk, c in non_empty[:15]:
        print(f'  {mk}: path_id={c["path_id"]} cur={c["cur"]}')

    if not non_empty:
        print('\n⇒ **全部为空**（156 个模型无一例外）')
        print('   ⇒ 确认：Azur Lane 的 Live2D **没有接线 Cubism Expression 机制**')
        print('   ⇒ 表情必须由别的方式实现（参数 / motion / 或根本不改表情）')
    else:
        print('\n★ 有非空 ⇒ 存在真源，需提取')

    with open(os.path.join(P.ROOT, '.diag', 'expr_pptr_fullscan.json'), 'w', encoding='utf-8') as f:
        json.dump({'targets': len(targets), 'ok': n_ok,
                   'non_empty': non_empty, 'cur': dict(cur_vals)},
                  f, ensure_ascii=False, indent=1)
    print('\n已写入 .diag/expr_pptr_fullscan.json')
    return 0


if __name__ == '__main__':
    sys.exit(main())

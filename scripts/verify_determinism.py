#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""verify_determinism.py — 验证生成器是否确定性（重跑产同一 md5）。

## 为什么需要

`rebuild_live2d_full.py` 头部记录过：
```
项目里曾有三条 Live2D 生成路径，产物格式互不相同：
  · bootstrap_rebuild.py  → extract_motions（关键帧线性为主）
  · update_pipeline.py    → extract_motions（同上）
  · rebuild_live2d_full   → AssetStudioModCLI（混合段类型，Bezier 占比高）

实测同一批产物：ougen_8/idle 的 Bezier 段占 62%，
            而 shuixinghao_2/idle16 只占 9%
⇒ 同一个库存在两种插值精度，"换个入口重建产物就变"
```

如果生成器有随机/时间戳/字典序依赖，那么：
```
· 无法判断"游戏更新导致的差异" vs "工具不确定性"
· verify_rebuild 永远失败
```

本脚本把「确定性」做成可测的。

## 检查方法

```
对每个（生成器，产物）配对：
  ① 记录当前产物 md5
  ② 备份产物
  ③ 重跑生成器
  ④ 比对新产物 md5
  ⑤ 差异分类：
       TIMESTAMP  —— diff 里只有日期/时间字段变
       RANDOM     —— diff 里是随机值
       ORDER      —— 键顺序变了但内容一样（json 未 sort_keys）
       REAL       —— 真的不一样（需排查）
  ⑥ 恢复备份（除非 --keep）
```

## 用法

    py -3 scripts/verify_determinism.py --list          # 列出可验证的配对
    py -3 scripts/verify_determinism.py --only build_l2d_behavior
    py -3 scripts/verify_determinism.py --all           # 全部（慢）

## 退出码

    0 = 全部确定性
    1 = 有不确定项
"""
import argparse
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
GALLERY = os.path.join(ROOT, 'Output', 'gallery_v2')

# ── 配对表：(生成器, [产物...], 额外参数)
# 只列「输入是静态文件、可快速重跑」的（不含依赖资产重建的）
PAIRS = [
    ('build_ship_l2d_map.py', ['ship_l2d_map.json'], []),
    ('build_l2d_behavior.py', ['l2d_behavior/'], ['--all', '--apply']),
    ('build_l2d_shift.py', ['ship_l2d_shift.json'], []),
    ('build_moc3_params.py', ['moc3_params.json'], []),
    ('build_moc3_param_ranges.py', ['moc3_param_ranges.json'], []),
    ('build_costume_params.py', ['costume_params.json'], []),
    ('build_motion_curve_sets.py', ['motion_curve_sets.json'], []),
    ('build_param_drawables.py', ['param_drawables.json'], []),
    ('build_curve_nature.py', ['curve_nature.json'], []),
    ('build_motion_chain_map.py', ['motion_chain.json'], []),
]


def md5_file(p):
    h = hashlib.md5()
    with io.open(p, 'rb') as f:
        while True:
            b = f.read(1 << 20)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def md5_dir(d):
    """目录：所有文件按相对路径排序后逐个 md5，再合起来算总 md5。"""
    items = []
    for name in sorted(os.listdir(d)):
        p = os.path.join(d, name)
        if os.path.isfile(p):
            items.append('%s=%s' % (name, md5_file(p)))
    return hashlib.md5('\n'.join(items).encode()).hexdigest(), len(items)


def snapshot(targets):
    """返回 {target: md5 或 (md5,count)}。"""
    out = {}
    for t in targets:
        p = os.path.join(GALLERY, t)
        if not os.path.exists(p):
            out[t] = None
            continue
        if os.path.isdir(p):
            out[t] = md5_dir(p)
        else:
            out[t] = md5_file(p)
    return out


def backup(targets):
    stamp = time.strftime('%Y%m%d-%H%M%S')
    bkdir = os.path.join(ROOT, '.diag', '_detbak_' + stamp)
    os.makedirs(bkdir, exist_ok=True)
    for t in targets:
        src = os.path.join(GALLERY, t)
        dst = os.path.join(bkdir, t.replace('/', '_').replace('\\', '_'))
        if not os.path.exists(src):
            continue
        if os.path.isdir(src):
            shutil.copytree(src, dst)
        else:
            shutil.copy2(src, dst)
    return bkdir


def restore(bkdir, targets):
    for t in targets:
        dst = os.path.join(GALLERY, t)
        src = os.path.join(bkdir, t.replace('/', '_').replace('\\', '_'))
        if not os.path.exists(src):
            continue
        if os.path.isdir(src):
            if os.path.isdir(dst):
                shutil.rmtree(dst)
            shutil.copytree(src, dst)
        else:
            shutil.copy2(src, dst)


def classify_diff(a_path, b_path):
    """差异分类（只对 json 做）。"""
    try:
        a = json.load(io.open(a_path, encoding='utf-8'))
        b = json.load(io.open(b_path, encoding='utf-8'))
    except Exception:
        return 'REAL', '非 JSON 或解析失败'

    # 内容相同但字节不同 ⇒ 键序/格式差异
    if a == b:
        return 'ORDER', '内容相同，字节不同（可能 json 未 sort_keys）'

    # 找第一个不同处，看是不是时间戳
    def find_diff(x, y, path=''):
        if type(x) != type(y):
            return path, x, y
        if isinstance(x, dict):
            ka, kb = set(x), set(y)
            if ka != kb:
                return path + '.<keys>', sorted(ka - kb), sorted(kb - ka)
            for k in x:
                r = find_diff(x[k], y[k], path + '.' + str(k))
                if r:
                    return r
            return None
        if isinstance(x, list):
            if len(x) != len(y):
                return path + '.<len>', len(x), len(y)
            for i, (i1, i2) in enumerate(zip(x, y)):
                r = find_diff(i1, i2, '%s[%d]' % (path, i))
                if r:
                    return r
            return None
        if x != y:
            return path, x, y
        return None

    d = find_diff(a, b)
    if not d:
        return 'REAL', '内容相同但类型/顺序异常'
    path, va, vb = d
    # 时间戳特征
    ts_keys = ('built_at', 'generated_at', 'timestamp', 'time', 'date', 'mtime')
    if any(k in path.lower() for k in ts_keys):
        return 'TIMESTAMP', '%s: %r → %r' % (path, va, vb)
    return 'REAL', '%s: %r → %r' % (path, va, vb)


def run_one(gen, targets, extra, keep=False):
    gen_path = os.path.join(ROOT, 'scripts', gen)
    if not os.path.isfile(gen_path):
        return {'gen': gen, 'status': 'GEN_MISSING'}

    before = snapshot(targets)
    if all(v is None for v in before.values()):
        return {'gen': gen, 'status': 'NO_OUTPUT', 'targets': targets}

    bkdir = backup(targets)
    try:
        cmd = [sys.executable, gen_path] + list(extra)
        env = {**os.environ, 'PYTHONIOENCODING': 'utf-8'}
        r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True,
                           encoding='utf-8', errors='replace', timeout=1800, env=env)
        if r.returncode != 0:
            restore(bkdir, targets)
            return {'gen': gen, 'status': 'RUN_FAIL', 'rc': r.returncode,
                    'err': (r.stderr or '')[-300:]}

        after = snapshot(targets)
        res = {'gen': gen, 'status': 'OK', 'targets': {}, 'kinds': {}}
        for t in targets:
            va, vb = before[t], after[t]
            key = va[0] if isinstance(va, tuple) else va
            keyb = vb[0] if isinstance(vb, tuple) else vb
            if va == vb:
                res['targets'][t] = 'SAME'
                res['kinds'].setdefault('SAME', 0)
                res['kinds']['SAME'] += 1
            else:
                kind, detail = ('REAL', 'hash mismatch')
                pa = os.path.join(GALLERY, t)
                pb = os.path.join(bkdir, t.replace('/', '_').replace('\\', '_'))
                if os.path.isfile(pa) and os.path.isfile(pb):
                    kind, detail = classify_diff(pb, pa)
                res['targets'][t] = kind
                res['kinds'][kind] = res['kinds'].get(kind, 0) + 1
                res.setdefault('details', {})[t] = detail
        return res
    finally:
        if not keep:
            restore(bkdir, targets)
            shutil.rmtree(bkdir, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--list', action='store_true')
    ap.add_argument('--all', action='store_true')
    ap.add_argument('--only', action='append', default=[])
    ap.add_argument('--keep', action='store_true', help='保留重跑产物（不恢复备份）')
    a = ap.parse_args()

    todo = PAIRS
    if a.only:
        todo = [x for x in PAIRS if any(o in x[0] for o in a.only)]

    if a.list:
        print('可验证的生成器配对：')
        for gen, targets, extra in todo:
            print('  %-34s → %s %s' % (gen, ', '.join(targets),
                                       ' '.join(extra) if extra else ''))
        return 0

    if not todo:
        print('没有匹配的配对')
        return 1

    results = []
    for gen, targets, extra in todo:
        print('>>> %s' % gen, end='  ', flush=True)
        t0 = time.time()
        r = run_one(gen, targets, extra, keep=a.keep)
        dt = time.time() - t0
        results.append(r)
        if r['status'] != 'OK':
            print('%s (%.1fs)' % (r['status'], dt))
        else:
            ks = r.get('kinds') or {}
            bad = sum(v for k, v in ks.items() if k != 'SAME')
            print('%s (%.1fs)' % ('✅ 确定性' if not bad else '⚠️ %d 项不确定' % bad, dt))

    print('\n' + '=' * 70)
    print('确定性验证汇总')
    print('=' * 70)
    n_ok = sum(1 for r in results if r['status'] == 'OK'
               and not sum(v for k, v in (r.get('kinds') or {}).items() if k != 'SAME'))
    for r in results:
        if r['status'] != 'OK':
            print('  %-34s %s' % (r['gen'], r['status']))
            continue
        for t, kd in (r.get('targets') or {}).items():
            if kd != 'SAME':
                d = (r.get('details') or {}).get(t, '')
                print('  %-34s %-24s %-10s %s' % (r['gen'], t, kd, d[:50]))
    print('\n%d/%d 个生成器确定性' % (n_ok, len(results)))
    return 0 if n_ok == len(results) else 1


if __name__ == '__main__':
    sys.exit(main())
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
    # 🔴 2026-12-10 审核修复：无参跑直接 sys.exit(1)（「缺探针结果：先跑 --probe」）
    #    管道里也是无参调用（被标 optional）⇒ 产物已过期一个多月
    #    ⇒ 这里改成显式标注「不可测」，而不是让它报 RUN_FAIL 混在噪声里
    #    ('build_param_drawables.py', ['param_drawables.json'], []),  # 已知不可测
    ('build_curve_nature.py', ['curve_nature.json'], []),
    # 🔴 2026-12-10 审核修复：缺 --write ⇒ 无参跑只打印不写盘
    #    ⇒ mtime 不变 ⇒ 永远报 NO_WRITE（假），掩盖了真实的 ORDER 非确定性
    #    实测：补 --write 后立刻抓到 PYTHONHASHSEED 依赖（已在生成器里修）
    ('build_motion_chain_map.py', ['motion_chain.json'], ['--write']),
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
    # ═══ 时间戳特征（2026-12-09 审核修复 bug）═══
    # ## 旧实现的错
    # ```
    # ts_keys = ('built_at','generated_at','timestamp','time','date','mtime')
    # if any(k in path.lower() for k in ts_keys):   # ← 子串匹配
    # ⇒ 'limit_time' 含 'time' ⇒ 被误判成 TIMESTAMP
    # ⇒ 实测：inputs/azdata/ship_l2d.json 里 3900/3900 行都有 limit_time
    #        任何对它取值的改动都会被当作"时间戳噪声"放行
    # ```
    # ## 新判据：按**字段名精确匹配**（取 path 最后一段的 leaf 名）
    # 只认真正的时间戳字段名，不做子串
    TS_EXACT = {
        'built_at', 'generated_at', 'updated_at', 'created_at',
        'timestamp', 'mtime', 'ctime', 'atime',
        'build_time', 'generated_time', 'gen_time',
    }
    leaf = path.rsplit('.', 1)[-1].strip('[]0123456789').lower() if path else ''
    if leaf in TS_EXACT:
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
            if va == vb:
                # ═══ 2026-12-09 审核发现：需区分「确定性」与「没写盘」═══
                # ## 为什么必须区分
                # ```
                # 审核实测：合成工程 + 一个只 print(1) 不写文件的生成器
                #   ⇒ {'status':'OK','targets':{'x.json':'SAME'}} ← 被判"确定性"
                # ⇒ 对"产物完全不产出"这类故障是假绿
                # ```
                # ## 判据：看 mtime 有没有前进
                # ```
                # 确定性生成器：会**重写**文件（内容同但 mtime 变）⇒ 算 SAME
                # 空转生成器：  不碰文件 ⇒ mtime 不变 ⇒ 报 NO_WRITE
                # ⚠️ 局限：若生成器内部有 "内容相同则跳过写入" 的优化，
                #    会被误报 NO_WRITE。本项目生成器都是无条件写，故可接受。
                # ```
                p = os.path.join(GALLERY, t)
                pbk = os.path.join(bkdir, t.replace('/', '_').replace('\\', '_'))
                wrote = True
                try:
                    if os.path.isfile(p) and os.path.isfile(pbk):
                        wrote = os.stat(p).st_mtime_ns != os.stat(pbk).st_mtime_ns
                    elif os.path.isdir(p) and os.path.isdir(pbk):
                        # ═══ 🔴 2026-12-10 审核修复：不能量目录自身 mtime ═══
                        # ## 问题（审核实测）
                        # ```
                        # 原地覆写目录内文件**不改变目录 mtime**：
                        #   dir mtime (before)      : 08:11:54
                        #   $ build_l2d_behavior --all --apply
                        #   dir mtime (after)       : 08:11:54   ← 没变
                        #   某个文件 mtime (after)  : 21:01:43   ← 变了
                        # ⇒ 判据恒报 NO_WRITE（假）
                        # ⇒ 而实际 132 个文件内容 md5 逐个比对：diffs: 0
                        #    ⇒ build_l2d_behavior **其实是确定性的**
                        # ```
                        # ## 修法：递归比每个文件（文件名集合 + mtime）
                        def _snap_dir(d):
                            out = {}
                            for root, _dirs, files in os.walk(d):
                                for fn in files:
                                    fp = os.path.join(root, fn)
                                    rel = os.path.relpath(fp, d)
                                    try:
                                        out[rel] = os.stat(fp).st_mtime_ns
                                    except OSError:
                                        out[rel] = -1
                            return out
                        sa, sb = _snap_dir(p), _snap_dir(pbk)
                        # 有任一文件 mtime 变（或文件集合变）就算写了盘
                        wrote = (set(sa.keys()) != set(sb.keys())) or any(
                            sa[k] != sb.get(k) for k in sa)
                except Exception:
                    wrote = True
                if wrote:
                    res['targets'][t] = 'SAME'
                    res['kinds']['SAME'] = res['kinds'].get('SAME', 0) + 1
                else:
                    res['targets'][t] = 'NO_WRITE'
                    res['kinds']['NO_WRITE'] = res['kinds'].get('NO_WRITE', 0) + 1
                    res.setdefault('details', {})[t] = '重跑后 mtime 未变 ⇒ 生成器可能没写盘'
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
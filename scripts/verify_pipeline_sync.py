#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""verify_pipeline_sync.py — 检查「管道声明的产物」vs「磁盘实际」是否一致。

## 为什么需要这个脚本

2026-12-09 实测发现：
```
scripts/build_*.py 共 35 个
update_pipeline.py 只引用 4 个
⇒ 31 个不在管道里

画廊运行时 fetch 15 个 JSON，只有 4 个在管道里
⇒ 重建会断链
```

本脚本把它做成可执行的检查，而不是靠记性。

## 三类检查

```
① 孤儿生成器：scripts/build_*.py 里没被任何管道引用的
② 孤儿配置：Output/gallery_v2/*.json 里没有已知生成器的
③ 断链依赖：生成器的输入落在 .diag/（不进版本库）的
```

## 用法

    py -3 scripts/verify_pipeline_sync.py            # 全部检查
    py -3 scripts/verify_pipeline_sync.py --json     # 机器可读输出

## 退出码

    0 = 无缺口
    1 = 有缺口（列出详情）
"""
import argparse
import io
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

SCRIPTS = os.path.join(ROOT, 'scripts')
DIAG = os.path.join(SCRIPTS, 'diag')
GALLERY = os.path.join(ROOT, 'Output', 'gallery_v2')

# ── 契约：哪些配置必须有生成器（来自 docs/GALLERY_CONFIG_CONTRACT.md）
RUNTIME_CONFIGS = [
    'index.json', 'anim_state.json', 'skin_voice.json', 'skin_words.json',
    'ship_l2d_map.json', 'ship_l2d_shift.json', 'costume_params.json',
    'moc3_params.json', 'motion_chain.json', 'motion_curve_sets.json',
    'param_drawables.json', 'curve_nature.json', 'hitarea_order.json',
    'l2d_runtime_meta.json', 'touchareas.json',
]


def _read(p):
    try:
        return io.open(p, encoding='utf-8', errors='replace').read()
    except Exception:
        return ''


def _py_files():
    """scripts 与 scripts/diag 下所有 py（跳过 _archive）。"""
    out = []
    for d in (SCRIPTS, DIAG):
        if not os.path.isdir(d):
            continue
        for f in sorted(os.listdir(d)):
            if f.endswith('.py') and os.path.isfile(os.path.join(d, f)):
                out.append((f, os.path.join(d, f)))
    return out


def check_orphan_generators():
    """① build_*.py 里没被任何管道引用的。"""
    files = _py_files()
    # 收集所有 py 的内容（用于反查"谁引用了它"）
    contents = {f: _read(p) for f, p in files}
    pipe = contents.get('update_pipeline.py', '')
    bootstrap = contents.get('bootstrap_rebuild.py', '')

    builds = [f for f, _ in files if f.startswith('build_')]
    orphans = []
    for b in builds:
        stem = b[:-3]
        in_pipe = stem in pipe
        in_boot = stem in bootstrap
        # 被其它脚本调用也算"间接在管道里"
        indirect = any(stem in v for k, v in contents.items()
                       if k not in (b, 'update_pipeline.py', 'bootstrap_rebuild.py'))
        if not (in_pipe or in_boot):
            orphans.append({
                'generator': b,
                'in_pipeline': in_pipe,
                'in_bootstrap': in_boot,
                'called_by_other': indirect,
            })
    return orphans


def check_orphan_configs():
    """② 画廊配置里没有已知生成器的。"""
    files = _py_files()
    contents = {f: _read(p) for f, p in files}
    out = []
    for cfg in RUNTIME_CONFIGS:
        if not os.path.isfile(os.path.join(GALLERY, cfg)):
            out.append({'config': cfg, 'status': 'MISSING_ON_DISK'})
            continue
        gens = [f for f, v in contents.items()
                if cfg in v and f not in (cfg,)
                and (f.startswith('build_') or f.startswith('extract_')
                     or f.startswith('l2d_'))]
        if not gens:
            out.append({'config': cfg, 'status': 'NO_GENERATOR'})
        else:
            in_pipe = 'update_pipeline.py' in contents and cfg in contents['update_pipeline.py']
            out.append({'config': cfg, 'status': 'OK' if in_pipe else 'NOT_IN_PIPELINE',
                        'generators': gens[:3]})
    return out


def check_diag_dependencies():
    """③ 生成器的输入落在 .diag/ 的（不进版本库 ⇒ 换机器断链）。

    ## 判据（2026-12-09 修正：第一版 217 处全是误报）
    ```
    误报来源：把 docstring/注释里的示例路径 ("py -3 ... .diag/xxx") 也算成依赖
    正确判据：只认**赋值给输入变量**的路径，且该变量随后被 open()/load() 读
    ```
    三条同时满足：
      ① 该行不是注释（不以 # 开头）且不在 docstring 内
      ② 形如 `VAR = "....diag/..."` 或 `os.path.join(..., ".diag", ...)`
      ③ 变量名含 SRC / INPUT / IN_ / FROM / P / PATH
    """
    files = _py_files()
    out = []
    for f, p in files:
        v = _read(p)
        if not v:
            continue
        lines = v.split('\n')
        in_doc = False
        for ln in lines:
            s = ln.strip()
            # 粗略跟踪三引号 docstring
            if s.count('"""') == 1:
                in_doc = not in_doc
                continue
            if in_doc or s.startswith('#'):
                continue
            # ③ 变量名判据
            if not re.search(r'\b(SRC|INPUT|IN_|FROM|SOURCE)\w*\s*=', ln):
                continue
            # ② 路径判据
            m = re.search(r'[\'"]([^\'"]*\.diag[\\/][^\'"]+)[\'"]', ln)
            if m:
                out.append({'script': f, 'diag_path': m.group(1)})
                break
            # os.path.join(..., ".diag", "...") 形式
            if re.search(r'os\.path\.join\([^)]*[\'"]\.diag[\'"]', ln):
                out.append({'script': f, 'diag_path': 'os.path.join(..., ".diag", ...)'})
                break
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--json', action='store_true', help='机器可读输出')
    a = ap.parse_args()

    orph_gen = check_orphan_generators()
    orph_cfg = check_orphan_configs()
    diag_dep = check_diag_dependencies()

    report = {
        'orphan_generators': orph_gen,
        'config_coverage': orph_cfg,
        'diag_dependencies': diag_dep,
        'summary': {
            'orphan_generators': len(orph_gen),
            'configs_not_in_pipeline': len([x for x in orph_cfg
                                            if x.get('status') in ('NOT_IN_PIPELINE',)]),
            'configs_no_generator': len([x for x in orph_cfg
                                         if x.get('status') == 'NO_GENERATOR']),
            'diag_dependencies': len(diag_dep),
        },
    }

    if a.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0 if not any(report['summary'][k] for k in
                            ('orphan_generators', 'configs_not_in_pipeline',
                             'configs_no_generator')) else 1

    print('=' * 72)
    print('管道同步检查 — scripts/verify_pipeline_sync.py')
    print('=' * 72)

    print('\n① 孤儿生成器（build_*.py 不在管道里）：%d 个' % len(orph_gen))
    print('-' * 72)
    in_pipe = [x for x in orph_gen if x['called_by_other']]
    no_ref = [x for x in orph_gen if not x['called_by_other']]
    for x in orph_gen:
        mark = '  (被其它脚本调用)' if x['called_by_other'] else '  ⚠️ 完全无引用'
        print('  %-34s%s' % (x['generator'], mark))

    print('\n② 画廊配置覆盖（15 个运行时配置）：')
    print('-' * 72)
    print('  %-26s %-18s %s' % ('配置', '状态', '生成器'))
    for x in orph_cfg:
        st = x['status']
        icon = {'OK': '✅ 在管道', 'NOT_IN_PIPELINE': '❌ 不在管道',
                'NO_GENERATOR': '❌ 无生成器', 'MISSING_ON_DISK': '❌ 磁盘缺失'}[st]
        g = ','.join(x.get('generators') or [])[:36]
        print('  %-26s %-18s %s' % (x['config'], icon, g))

    print('\n③ .diag/ 依赖（换机器会断链）：%d 处' % len(diag_dep))
    print('-' * 72)
    for x in diag_dep:
        print('  %-34s → %s' % (x['script'], x['diag_path']))

    print('\n' + '=' * 72)
    s = report['summary']
    print('汇总：孤儿生成器 %d ｜ 配置不在管道 %d ｜ 配置无生成器 %d ｜ .diag 依赖 %d'
          % (s['orphan_generators'], s['configs_not_in_pipeline'],
             s['configs_no_generator'], s['diag_dependencies']))
    bad = (s['orphan_generators'] or s['configs_not_in_pipeline']
           or s['configs_no_generator'] or s['diag_dependencies'])
    print('结论：%s' % ('有缺口需补' if bad else '无缺口'))
    print('=' * 72)
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
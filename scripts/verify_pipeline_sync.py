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


def _pipeline_call_sites():
    """从 update_pipeline 的 STAGES 里抽出**真实调用点**（不是全文子串）。

    ## 为什么必须这样（2026-12-09 审核发现 blocker）
    ```
    第一版：in_pipe = stem in pipe      # pipe = update_pipeline.py 全文
    ⇒ 审核实测：把脚本名写成一行注释（# AUDIT-PROBE: build_xxx）
      孤儿计数从 30 掉回 29 —— **一行注释就洗白了**
    ⇒ 更严重后果：anim_state.json 被误判"在管道 ✅"
      实际 extract_anim_state.py 在管道里**零调用点**
      （只有 L1096 注释和 L1113 日志文案提到它）
    ```

    ## 正确判据
    ```
    ① 解析 update_pipeline.py 的 STAGES，取每个 Stage 的 fn
    ② inspect.getsource(fn) 里找脚本名
    ③ 也扫 st_* 函数体（因为 run([PY, 'scripts/xxx.py']) 在函数体内）
    ```
    最简单可靠的做法：抽出**所有 run([PY, '...']) 的真实调用参数**。
    """
    p = os.path.join(SCRIPTS, 'update_pipeline.py')
    if not os.path.isfile(p):
        return set(), {}
    src = _read(p)

    # ① 抽出所有真实的脚本引用。三类来源：
    #    a) run([PY, 'scripts/xxx.py', ...])      直接字面量
    #    b) STEPS 表里的 ('xxx.py', '产物', N)     清单形态（l2d_configs 用）
    #    c) _cmd('xxx.py')                         bootstrap 包装
    called = set()
    for m in re.finditer(r"run\(\s*\[\s*PY\s*,\s*['\"]([^'\"]+\.py)['\"]", src):
        called.add(os.path.basename(m.group(1)))
    for m in re.finditer(r"_cmd\(\s*['\"]([^'\"]+\.py)['\"]", src):
        called.add(os.path.basename(m.group(1)))

    # b) STEPS 清单：形如 ('build_xxx.py', 'prod.json', 10000[, [], True]),
    #    只认**位于元组首元素**的 .py 字面量
    #    ═══ 2026-12-09 审核发现：必须过滤注释行 ═══
    #    ```
    #    攻击复现：在 update_pipeline.py 追加
    #      # AUDIT: ('build_bg_meta.py', 'prod.json', 10000) should NOT count
    #    ⇒ 旧正则照样匹配 ⇒ 孤儿 29（应为 30）
    #    ⇒ 上一轮 REJECT 的核心攻击以「STEPS 形注释」变体原样复现
    #    ```
    #    修法：先按行切分，跳过注释行与 docstring，再在剩余文本里匹配
    code_lines = []
    in_doc = False
    for ln in src.split('\n'):
        st = ln.strip()
        if st.count('"""') == 1:
            in_doc = not in_doc
            continue
        if in_doc:
            continue
        if st.startswith('#'):
            continue
        code_lines.append(ln)
    code_only = '\n'.join(code_lines)

    for m in re.finditer(
            r"\(\s*['\"]([A-Za-z0-9_/]+\.py)['\"]\s*,\s*"
            r"(?:None|['\"][^'\"]*['\"])\s*,\s*\d",
            code_only):
        called.add(os.path.basename(m.group(1)))

    # ③ 记录每个脚本出现在哪些**非注释**行，便于报告
    locs = {}
    for i, ln in enumerate(src.split('\n'), 1):
        st = ln.strip()
        if st.startswith('#'):
            continue
        for c in called:
            if c in ln:
                locs.setdefault(c, []).append(i)
    return called, locs


def check_orphan_generators():
    """① build_*.py 里**没有真实调用点**的。"""
    files = _py_files()
    contents = {f: _read(p) for f, p in files}
    called_in_pipe, locs = _pipeline_call_sites()

    # bootstrap 的真实调用
    boot = contents.get('bootstrap_rebuild.py', '')
    boot_calls = set()
    for m in re.finditer(r"['\"]([A-Za-z0-9_]+\.py)['\"]", boot):
        boot_calls.add(m.group(1))

    builds = [f for f, _ in files if f.startswith('build_')]
    orphans = []
    for b in builds:
        stem = b[:-3]
        in_pipe = (b in called_in_pipe) or (stem in called_in_pipe)
        in_boot = (b in boot_calls) or (stem in boot_calls)
        # 被其它脚本调用（间接）：只查 import 语句，不查全文
        indirect = False
        for k, v in contents.items():
            if k in (b, 'update_pipeline.py', 'bootstrap_rebuild.py'):
                continue
            if re.search(r'(from|import)\s+' + re.escape(stem) + r'\b', v):
                indirect = True
                break
        if not (in_pipe or in_boot):
            orphans.append({
                'generator': b,
                'in_pipeline': in_pipe,
                'in_bootstrap': in_boot,
                'called_by_other': indirect,
                'pipe_lines': locs.get(b, [])[:5],
            })
    return orphans


def check_orphan_configs():
    """② 画廊配置里没有**真实写入点**的（不是"文中出现过"）。

    ## 为什么改判据（2026-12-09 审核发现）
    ```
    第一版：gens = [f for f,v in contents if cfg in v and f.startswith('build_')]
    ⇒ 审核实测两个失效：
       ① index.json 这种通用名被十几处提到 ⇒ 恒 OK
       ② anim_state.json 被误判"✅ 在管道"，实际管道零调用点
    ```
    ## 新判据
    ```
    生成器 = 该脚本以**写模式**打开这个文件（open(...,'w') / json.dump 目标）
    在管道 = 该生成器在 update_pipeline 的真实 run([...]) 调用里
    ```
    """
    files = _py_files()
    contents = {f: _read(p) for f, p in files}
    called_in_pipe, _ = _pipeline_call_sites()

    out = []
    for cfg in RUNTIME_CONFIGS:
        if not os.path.isfile(os.path.join(GALLERY, cfg)):
            out.append({'config': cfg, 'status': 'MISSING_ON_DISK'})
            continue

        gens = _find_writers(cfg, contents)
        if not gens:
            out.append({'config': cfg, 'status': 'NO_WRITER'})
            continue

        in_pipe = any(g in called_in_pipe for g in gens)
        out.append({
            'config': cfg,
            'status': 'OK' if in_pipe else 'NOT_IN_PIPELINE',
            'generators': sorted(gens)[:3],
        })
    return out


def _find_writers(cfg, contents):
    """找真实以写模式产出 cfg 的脚本。

    ## 判据（2026-12-09 第二次修正）
    第一版只查「cfg 名附近 300 字符内有 open(...,'w')」
    => 实测失效：build_ship_l2d_map.py 用
         OUT_PATH = os.path.join(..., 'ship_l2d_map.json')
         open(OUT_PATH, 'w')
       cfg 名与写操作距离远，抓不到 => 报「无写入点」

    ## 新判据（两条任一命中）
    ① cfg 名附近 400 字符内有写操作
    ② 该文件里有 `VAR = ...<cfg>...`，且 VAR 被 open(...,'w') / json.dump 使用
    """
    WRITE_CTX = re.compile(r"open\([^)]*['\"]w|json\.dump|write_text|\.write\(")
    gens = []
    for f, v in contents.items():
        if not (f.startswith('build_') or f.startswith('extract_') or f.startswith('l2d_')):
            continue
        if cfg not in v:
            continue

        hit = False
        for m in re.finditer(re.escape(cfg), v):
            ctx = v[max(0, m.start() - 400): m.start() + 400]
            if WRITE_CTX.search(ctx):
                hit = True
                break
        if hit:
            gens.append(f)
            continue

        for m in re.finditer(
                r'^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*[^\n]*' + re.escape(cfg),
                v, re.M):
            var = m.group(1)
            # ① open(VAR,'w')
            if re.search(r"open\(\s*" + re.escape(var) + r"\s*,\s*['\"][wa]", v):
                hit = True
                break
            # ② json.dump(..., VAR)
            if re.search(r"json\.dump\([^)]*\b" + re.escape(var) + r"\b", v):
                hit = True
                break
            # ═══ ③ 2026-12-09 审核发现的关键漏报：VAR → argparse default → args.x ═══
            # ```
            # 实测三个配置全报 NO_WRITER，但都有明确写入点：
            #   anim_state.json  extract_anim_state.py L48 OUT_PATH
            #                    → L304 ap.add_argument('--out', default=OUT_PATH)
            #                    → L332 with open(args.out,'w') as f
            #   skin_voice.json  extract_cv_voice.py L43 DEF_MAP
            #                    → L789 a.map or DEF_MAP
            #                    → L745 json.dump(old, open(map_path,'w'))
            #   skin_words.json  build_skin_words.py L48 DEF_OUT
            #                    → L316 default=DEF_OUT
            #                    → L371 open(a.out,'wb').write(...)
            # ⇒ 管线里 args.* 才是主流写法，只查直接用法必然漏报
            # ```
            # 判据：该 VAR 被 add_argument 的 default 引用，且文件里有 args/a.* 写操作
            if re.search(r"add_argument\([^)]*default\s*=\s*" + re.escape(var), v):
                if re.search(r"open\(\s*(?:args|a)\.[A-Za-z_]+\s*,\s*['\"][wa]", v) \
                   or re.search(r"open\(\s*map_path\s*,\s*['\"][wa]", v):
                    hit = True
                    break
            # ④ VAR 被赋给另一个变量再写
            if re.search(r"open\(\s*" + re.escape(var) + r"[^)]*\)\s*\.write", v):
                hit = True
                break
        if hit:
            gens.append(f)
    return gens


def check_diag_dependencies():
    """③ 代码里读 `.diag/` 的地方（不进版本库 ⇒ 换机器断链）。

    ## 为什么放宽判据（2026-12-09 审核发现 high）
    ```
    第一版：只认赋值给 SRC/INPUT/IN_/FROM/SOURCE 的路径
    ⇒ 审核实测：报 3 处，实际 **70 行 / 63 脚本** 在读 .diag
    ⇒ 漏报里包含**管道自己在用的**：
        update_pipeline.py:1121  json.load(open(os.path.join(ROOT,'.diag','l2d_motion_audit.json')))
        —— st_live2d 的 motion_audit 闸门就靠它，换机器直接静默降级
    ```
    ## 新判据
    ```
    该行含 .diag 且含 open/load/isfile/glob/listdir/stat/exists
    排除：注释行、docstring 内、print/log 文案
    ```
    """
    files = _py_files()
    out = []
    READ_OPS = re.compile(r'\b(open|json\.load|load|isfile|isdir|exists|glob|listdir|stat)\s*\(')
    # ═══ 2026-12-09 审核发现：必须区分读/写 ═══
    # ```
    # 70 行里 12 行是**往 .diag 写**临时产物（截图/进度/json 中间件）
    # 换机器完全不会断链 ⇒ 属误报
    # 实测误报样本：
    #   rebuild_live2d_full.py:246  open(...'.diag', f'rebuild_progress_{stamp}.json','w')
    #   c4_accept_after_fix.py:228  open('.diag/c4_accept.json','w')
    #   perf_cost.py:130            json.dump(out, open(...'.diag','_perf_cost.json'),'w')
    # ⇒ 真实依赖应为 58 行，不是 70
    # ```
    WRITE_OPS = re.compile(r"open\([^)]*['\"][wa]\+?['\"]|json\.dump|\.write\(|write_text")
    for f, p in files:
        v = _read(p)
        if not v or '.diag' not in v:
            continue
        in_doc = False
        for i, ln in enumerate(v.split('\n'), 1):
            s = ln.strip()
            if s.count('"""') == 1:
                in_doc = not in_doc
                continue
            if in_doc or s.startswith('#'):
                continue
            if '.diag' not in ln:
                continue
            if re.match(r'^(log|print)\s*\(', s):
                continue
            # 写操作不算"依赖"（换机器只是丢临时产物，不断链）
            if WRITE_OPS.search(ln) and not re.search(r'json\.load|isfile|exists|glob', ln):
                continue
            if not READ_OPS.search(ln):
                continue
            out.append({'script': f, 'line': i, 'code': s[:110]})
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
                                            if x.get('status') == 'NOT_IN_PIPELINE']),
            'configs_no_generator': len([x for x in orph_cfg
                                         if x.get('status') == 'NO_WRITER']),
            'configs_missing': len([x for x in orph_cfg
                                    if x.get('status') == 'MISSING_ON_DISK']),
            'diag_dependencies': len(diag_dep),
        },
    }

    if a.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        s = report['summary']
        return 0 if not (s['orphan_generators'] or s['configs_not_in_pipeline']
                         or s['configs_no_generator'] or s['diag_dependencies']) else 1

    print('=' * 74)
    print('管道同步检查 — scripts/verify_pipeline_sync.py')
    print('=' * 74)

    print('\n① 孤儿生成器（build_*.py 无真实调用点）：%d 个' % len(orph_gen))
    print('-' * 74)
    for x in orph_gen:
        mark = '  (被 import)' if x['called_by_other'] else '  ⚠️ 完全无引用'
        print('  %-38s%s' % (x['generator'], mark))

    print('\n② 画廊配置覆盖（%d 个运行时配置）：' % len(RUNTIME_CONFIGS))
    print('-' * 74)
    print('  %-26s %-18s %s' % ('配置', '状态', '写入点'))
    ICON = {'OK': '✅ 在管道', 'NOT_IN_PIPELINE': '❌ 不在管道',
            'NO_WRITER': '❌ 无写入点', 'MISSING_ON_DISK': '❌ 磁盘缺失'}
    for x in orph_cfg:
        g = ','.join(x.get('generators') or [])[:34]
        print('  %-26s %-18s %s' % (x['config'], ICON.get(x['status'], x['status']), g))

    print('\n③ .diag/ 依赖（换机器会断链）：%d 行' % len(diag_dep))
    print('-' * 74)
    # 按脚本聚合，管道自己最优先
    by_script = {}
    for x in diag_dep:
        by_script.setdefault(x['script'], []).append(x)
    pipe_self = [s for s in by_script if s == 'update_pipeline.py']
    if pipe_self:
        print('  🔴 管道自己在读（最高优先）:')
        for x in by_script['update_pipeline.py']:
            print('     update_pipeline.py:%-5d %s' % (x['line'], x['code']))
    others = sorted((s for s in by_script if s not in pipe_self),
                    key=lambda s: -len(by_script[s]))
    print('  其余脚本（%d 个）：' % len(others))
    for s in others[:20]:
        print('     %-40s %d 行' % (s, len(by_script[s])))
    if len(others) > 20:
        print('     …（还有 %d 个脚本）' % (len(others) - 20))

    print('\n' + '=' * 74)
    s = report['summary']
    print('汇总：孤儿生成器 %d ｜ 配置不在管道 %d ｜ 配置无写入点 %d ｜ .diag 依赖 %d 行'
          % (s['orphan_generators'], s['configs_not_in_pipeline'],
             s['configs_no_generator'], s['diag_dependencies']))
    bad = (s['orphan_generators'] or s['configs_not_in_pipeline']
           or s['configs_no_generator'] or s['diag_dependencies'])
    print('结论：%s' % ('有缺口需补' if bad else '无缺口'))
    print('=' * 74)
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
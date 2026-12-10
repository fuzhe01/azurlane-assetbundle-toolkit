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
import ast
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


def _resolve_name_arg(name, tree, called, lines_of, _basename):
    """把 run(argv) 里的 Name 回溯到它的赋值/循环来源，抽出 .py。

    ═══ 🔴 2026-12-10 审核修复（第二次修）═══
    ```
    第一版失败原因：遇到第一个「target 里有这个变量名」的 For 就
    continue 处理完 → 实际是处理了 L1162 那个（iter 是 Tuple 字面量），
    但 L1595 那个（iter 是 Name 'steps'）被跳过了？
    不 —— 真正原因是**同一变量名 argv 在多个函数里复用**：
      L1162  for name, argv in [(...)]        ← iter 是 List 字面量
      L1595  for label, argv in steps         ← iter 是 Name('steps')
    第一版对 L1162 抽到了 5 个 .py（l2d_motion_audit 等），
    但对 L1595 没抽到 build_bg_meta.py —— 因为二级回溯 steps 时
    用的 ast.walk(tree) 找到了**另一个** steps 赋值。
    ⇒ 修法：二级回溯时限定在「同一函数作用域」内找
    ```
    """
    # ① 直接赋值：argv = [PY, 'x.py']
    for node in ast.walk(tree):
        val = None
        if isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name) and t.id == name:
                    val = node.value
        elif isinstance(node, ast.AnnAssign):
            if isinstance(node.target, ast.Name) and node.target.id == name:
                val = node.value
        if val is None:
            continue
        if isinstance(val, (ast.List, ast.Tuple)):
            for el in val.elts:
                b = _basename(getattr(el, 'value', None))
                if b:
                    called.add(b)
                    lines_of.setdefault(b, []).append(node.lineno)

    # ② for <...> in <iter> 形式（逐个 For 都处理，不 break）
    for node in ast.walk(tree):
        if not isinstance(node, ast.For):
            continue
        tgt = node.target
        names = []
        if isinstance(tgt, ast.Name):
            names = [tgt.id]
        elif isinstance(tgt, ast.Tuple):
            names = [e.id for e in tgt.elts if isinstance(e, ast.Name)]
        if name not in names:
            continue
        idx = names.index(name)
        it = node.iter

        # 收集候选元素列表
        elem_lists = []
        if isinstance(it, (ast.List, ast.Tuple)):
            elem_lists.append(it.elts)
        elif isinstance(it, ast.Name):
            # 二级：找 iter 变量的赋值（**限定在同函数作用域**）
            for n2 in ast.walk(_enclosing_scope(tree, node.lineno)):
                v2 = None
                if isinstance(n2, ast.Assign):
                    for t2 in n2.targets:
                        if isinstance(t2, ast.Name) and t2.id == it.id:
                            v2 = n2.value
                elif isinstance(n2, ast.AnnAssign):
                    if isinstance(n2.target, ast.Name) and n2.target.id == it.id:
                        v2 = n2.value
                if v2 is not None and isinstance(v2, (ast.List, ast.Tuple)):
                    elem_lists.append(v2.elts)

        for elems in elem_lists:
            for el in elems:
                if not isinstance(el, ast.Tuple):
                    continue
                if idx >= len(el.elts):
                    continue
                sub = el.elts[idx]
                if isinstance(sub, (ast.List, ast.Tuple)):
                    for e2 in sub.elts:
                        b = _basename(getattr(e2, 'value', None))
                        if b:
                            called.add(b)
                            lines_of.setdefault(b, []).append(el.lineno)
                else:
                    b = _basename(getattr(sub, 'value', None))
                    if b:
                        called.add(b)
                        lines_of.setdefault(b, []).append(el.lineno)


def _enclosing_scope(tree, lineno):
    """返回 lineno 所在的最近的函数节点（找不到就返回整个 tree）。"""
    best = None
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if node.lineno <= lineno <= (getattr(node, 'end_lineno', 10 ** 9) or 10 ** 9):
                if best is None or node.lineno > best.lineno:
                    best = node
    return best if best is not None else tree


def _pipeline_call_sites():
    """从 update_pipeline 里抽**真实调用点**（用 ast，不是正则）。

    ## 为什么必须换 ast（2026-12-09 审核实测）
    ```
    正则扫文本的方案被 9 种变体中的 8 种骗过：
      V2 行尾注释     x = 1  # ('build_x.py', 'p.json', 1)      → 骗过
      V3 普通字符串   _S = "('build_x.py', 'p.json', 1)"        → 骗过
      V4 log 文案     log("('build_x.py', 'p.json', 1)")        → 骗过
      V5 单行 docstring [三引号]('build_x.py', 'p.json', 1)[三引号]  → 骗过
      V7 隐式拼接多行字符串                                      → 骗过
      V8 真实元组但不在 STEPS  _AUDIT_STEPS = [(...)]            → 骗过
    并且引入**误杀**：
      M1 _Q = [单引号包三个双引号]（合法代码）                → called 45→30
      M3 # [三引号]  注释行                                  → called 45→30
      M4 x = 1  # [三引号]  行尾注释                          → called 45→30
    ⇒ code_only 的 s.count([三引号])==1 翻转判据极脆：
      一个注释掉的 [三引号] 就能把后续全文当 docstring 跳过，
      15 个真调用点被静默吞掉 ⇒ 假绿变**假红**
    ```

    ## AST 判据
    ```
    遍历全部 ast.Call 节点，取 func 名为 run（或 _cmd）的调用
    在其 args[0]（List/Tuple）里找字符串常量，提取 .py basename
    ⇒ 注释、字符串字面量、log 文案、docstring 里的同形元组**天然不计入**
    ⇒ 不会被 [三引号] 误判吞行
    ```
    """
    p = os.path.join(SCRIPTS, 'update_pipeline.py')
    if not os.path.isfile(p):
        return set(), {}
    src = _read(p)
    try:
        tree = ast.parse(src)
    except SyntaxError as e:
        print('[!] update_pipeline.py 语法错误，无法 ast 分析: %s' % e)
        return set(), {}

    called = set()
    lines_of = {}

    def _basename(x):
        if not isinstance(x, str):
            return None
        if not x.endswith('.py'):
            return None
        return os.path.basename(x.replace('\\', '/'))

    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        fn = node.func
        fname = None
        if isinstance(fn, ast.Name):
            fname = fn.id
        elif isinstance(fn, ast.Attribute):
            fname = fn.attr
        # 只认 run(...) 与 _cmd(...)
        if fname not in ('run', '_cmd'):
            continue
        for a in node.args:
            # run([PY, 'scripts/x.py', ...])  ⇒ args[0] 是 List
            if isinstance(a, (ast.List, ast.Tuple)):
                for el in a.elts:
                    b = _basename(getattr(el, 'value', None))
                    if b:
                        called.add(b)
                        lines_of.setdefault(b, []).append(node.lineno)
            # _cmd('x.py') / run('x.py')
            b = _basename(getattr(a, 'value', None))
            if b:
                called.add(b)
                lines_of.setdefault(b, []).append(node.lineno)
            # ═══ 🔴 2026-12-10 审核修复：run(argv) 变量形式 ═══
            # ## 问题（审核实测）
            # ```
            # st_bg_meta 用这种写法：
            #   steps = [
            #       ('bg_char_flags', [PY, 'scripts/diag/break_bg_cycle.py']),
            #       ('bg_meta',       [PY, 'scripts/build_bg_meta.py', '--allow-unlabeled']),
            #   ]
            #   for label, argv in steps:
            #       rc, so, se = run(argv, timeout=3600, ...)
            # ⇒ run 的实参是 Name('argv')，不是 List 字面量
            # ⇒ AST 提取不到 ⇒ build_bg_meta.py 被列进「完全无引用」的孤儿
            # ⇒ **孤儿清单不能直接当待办用**
            # ```
            # ## 修法：见到 Name 实参，回溯它的赋值来源
            # ```
            # ① 找同文件里所有「给这个名字赋值」的地方
            # ② 若值是 List/Tuple 字面量 ⇒ 直接抽 .py
            # ③ 若是 for 循环的目标（for x, y in LIST）⇒ 抽 LIST 里每个元组的元素
            # ```
            if isinstance(a, ast.Name):
                _resolve_name_arg(a.id, tree, called, lines_of, _basename)

    # ── STEPS 表：只认赋值给 STEPS 的 List，且元组首元素是 .py 字符串
    # ⚠️ 但 2026-12-10 起，`steps = [...]`（小写、循环消费）也要认
    #    —— 见下方第二遍扫描
    # 这样 V8「真实元组但不在 STEPS」不会污染
    for node in ast.walk(tree):
        targets = []
        if isinstance(node, ast.Assign):
            targets = node.targets
            value = node.value
        elif isinstance(node, ast.AnnAssign):
            targets = [node.target]
            value = node.value
        else:
            continue
        is_steps = any(isinstance(t, ast.Name) and t.id == 'STEPS' for t in targets)
        if not is_steps or not isinstance(value, ast.List):
            continue
        for el in value.elts:
            if not isinstance(el, ast.Tuple) or not el.elts:
                continue
            b = _basename(getattr(el.elts[0], 'value', None))
            if b:
                called.add(b)
                lines_of.setdefault(b, []).append(el.lineno)

    return called, lines_of

# ═══════════════════════════════════════════════════════════════════════
# 孤儿白名单（2026-12-10 加）
#
# ## 为什么需要
# ```
# 原实现把所有「不在管线里的 build_*.py」都记为孤儿
# ⇒ 但其中大量是**探索/调参过程**、**文档生成工具**、**手工工具**
# ⇒ 它们本来就不该进管线，记为孤儿是误报
# ⇒ 24 个孤儿里只有 3 个是真需要接入的
# ⇒ 指标永远红 ⇒ 失去意义
# ```
#
# ## 每条必须带理由（防止下个会话不知道为什么豁免）
# ═══════════════════════════════════════════════════════════════════════
EXEMPT_ORPHANS = {
    # ── E. 探索/调参过程（一次性，产出的是实验数据不是正式产物）──
    'build_n_align.py': 'n_align 调参第 1 版，产出 n_align_test.json（实验）',
    'build_n_align2.py': 'n_align 调参第 2 版，被 final 取代',
    'build_n_align_all.py': 'n_align 全量扫描，产出 sift_full（中间件）',
    'build_n_align_final.py': 'n_align 调参终版，用于确定参数后手工迁移',
    'build_n_align_sift.py': 'n_align SIFT 特征实验',
    'build_n_samesource.py': '同源判定实验（--sample 模式）',
    'build_face_slot_subpixel.py': 'face 亚像素调参实验',
    'build_face_slots_n.py': 'face 槽位数实验',
    'build_face_subpixel_hi.py': 'face 高精度亚像素实验',

    # ── F. 文档/索引工具（产出的是给人看的索引，不是运行时产物）──
    'build_behavior_spec.py': '生成行为规格文档（--dump 模式）',
    'build_docs_index.py': '文档索引生成器',
    'build_lua_func_index.py': 'Lua 函数索引（文档用途）',
    'build_mechanism_parity.py': '机制对照表（文档用途）',
    'build_name_map.py': '名字映射表（文档用途）',
    'build_port_manifest.py': '端口清单（--check 只读）',

    # ── G. 手工工具（人工介入时跑，不该自动执行）──
    'build_bgm_index.py': 'BGM 索引，带 --dir/--out/--rescan 手工参数',
    'build_face_slot_offsets.py': 'face 偏移量手工标定产物',
    'build_l2d_motion_pool.py': '动作池分析（--print/--reweight 分析模式）',
    'build_physics_overrides.py': '物理覆盖手工配置',
    'build_interaction_json.py': 'interaction.json 手工生成（--name 单模型）',
    'build_vendor_three_entries.py': 'vendor 三入口清单（一次性）',
}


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
                # 🔴 2026-12-10：白名单里的标为豁免，不算真孤儿
                'exempt': EXEMPT_ORPHANS.get(b),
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

        # ═══ 2026-12-09 第三次修正：any() 会掩盖孤儿写入者 ═══
        # ## 审核发现
        # ```
        # 旧：in_pipe = any(g in called_in_pipe for g in gens)
        # ⇒ index.json 有 2 个写入者，1 个在管道 1 个不在 ⇒ 判 OK
        #   但那个"不在管道"的正是孤儿清单里的脚本
        # ⇒ 同一份报告里 ① 说它"完全无引用"、② 却用它掩盖
        # ```
        # ## 修法
        # ```
        # 分三态：
        #   ALL_IN_PIPE    全部写入者都在管道  ⇒ OK
        #   PARTIAL        部分在管道          ⇒ OK 但列待办（孤儿写入者）
        #   NONE_IN_PIPE   全都不在管道        ⇒ NOT_IN_PIPELINE（红）
        # ```
        in_pipe_list = [g for g in gens if g in called_in_pipe]
        out_list = [g for g in gens if g not in called_in_pipe]
        if not in_pipe_list:
            status = 'NOT_IN_PIPELINE'
        elif out_list:
            status = 'PARTIAL'
        else:
            status = 'OK'
        out.append({
            'config': cfg,
            'status': status,
            'generators': sorted(gens)[:3],
            'orphan_writers': sorted(out_list) if out_list else [],
        })
    return out


def _find_writers(cfg, contents, paths=None):
    """找真实以写模式产出 cfg 的脚本（用 ast，不是正则）。

    ## 为什么必须换 ast（2026-12-09 审核后的第 8 次尝试）
    ```
    正则方案被审核逐条击穿，每条都要打补丁：
      ① mode 判定：'utf-8' 的 'utf' 匹配 [rwaxb+t]{1,4} ⇒ 纯读被判写
      ② open(VAR,'w')：全文搜 ⇒ VAR 恰好与别处 open 参数同名 ⇒ 误报
      ③ add_argument(default=VAR) + 文件里有任意写 ⇒ 连坐 ⇒ 幽灵写入者
      ④ 形参被写：def prep(p,n) 的 p 被写就认 ⇒ 与 VAR 毫无关系也命中
    实测：build_cg_slots.py 的 IDX（只读 index.json）被误判为写入者
          extract_cv_voice.py 的 DEF_MAP（真写 skin_voice.json）反而漏掉
    ⇒ 逐条打补丁是死路，判据形态本身就是错的
    ```

    ## AST 判据
    ```
    ① 找所有 open(...) 调用，取其 mode 实参（第 2 个位置参数或 mode= 关键字）
    ② 取该 open 的第 1 个参数，展开成"表达式里出现的所有字符串常量"
    ③ 若 cfg 名出现在这些常量里，且 mode 含 w/a/x ⇒ 该文件的写入目标包含 cfg
    ④ json.dump(obj, f) 里的 f 若是 open(...) 调用 ⇒ 递归按 ①②③ 处理
    ⑤ 变量间接：VAR = <含 cfg 的表达式>，若 VAR 被用作 open 的第 1 参数 ⇒ 也算
       （AST 天然处理：比较 ast 节点身份，不是文本匹配）
    ```
    """
    import ast as _ast

    gens = []
    for f, v in contents.items():
        # ═══ 2026-12-09 审核 D2：前缀白名单漏报真写入者，改为排除式 ═══
        # ```
        # 旧：只扫 build_* / extract_* / l2d_*
        # ⇒ export_costume_params.py（真写 costume_params.json）完全消失
        # ⇒ merge_n_variants.py（merge_ 前缀）同理
        # ⇒ 实测：去掉前缀过滤后 export_costume_params 立刻出现
        # ```
        # 新：只排除已知的临时/归档前缀，其余全扫
        SKIP_PREFIX = ('_archive', '_tmp', '_audit', '_x_', '_bak')
        if f.startswith(SKIP_PREFIX):
            continue
        if cfg not in v:
            continue
        try:
            tree = _ast.parse(v)
        except SyntaxError:
            continue

        def _strs(node):
            """展开一个表达式里所有字符串常量。"""
            out = []
            for n in _ast.walk(node):
                if isinstance(n, _ast.Constant) and isinstance(n.value, str):
                    out.append(n.value)
            return out

        def _path_matches(node, cfgname):
            """该路径表达式是否**精确**指向 cfgname。

            ## 为什么不能用 `cfg in x`（2026-12-09 审核 D1）
            ```
            子串匹配把 index.json 判给了三个没写它的脚本：
              build_lua_func_index.py  → 'lua_func_index.json'  含 'index.json'
              l2d_freeze_replay.py     → '_light_index.json'    含 'index.json'
              build_l2d_behavior.py    → '_index.json'          含 'index.json'
            ⇒ 声称"不再误报 build_cg_slots"只对了一个方向，同时**新引入 3 个假阳性**
            ```
            ## 判据
            ```
            取表达式里每个字符串常量的 **basename**，与 cfg 精确相等
            （'Output/gallery_v2/index.json' → 'index.json' == cfg ⇒ 命中）
            （'lua_func_index.json' → 'lua_func_index.json' != 'index.json' ⇒ 不命中）
            ```
            """
            for x in _strs(node):
                b = os.path.basename(x.replace('\\', '/'))
                if b == cfgname:
                    return True
            return False

        def _mode_of(call):
            """取 open 调用的 mode。第 2 位置参数，或 mode= 关键字。"""
            if len(call.args) >= 2:
                vals = _strs(call.args[1])
                if vals:
                    return vals[0]
            for kw in call.keywords:
                if kw.arg == 'mode':
                    vals = _strs(kw.value)
                    if vals:
                        return vals[0]
            return None

        def _writes_cfg(call):
            """该 open 调用是否写 cfg。"""
            if not isinstance(call, _ast.Call):
                return False
            fn = call.func
            # 识别 open / io.open
            name = None
            if isinstance(fn, _ast.Name):
                name = fn.id
            elif isinstance(fn, _ast.Attribute):
                name = fn.attr
            if name != 'open':
                return False
            if not call.args:
                return False
            # ═══ 2026-12-09 审核 D1：basename 精确比对，不是子串 ═══
            if not _path_matches(call.args[0], cfg):
                return False
            mode = _mode_of(call)
            if mode and any(c in mode for c in 'wax'):
                return True
            return False

        hit = False
        # ① 直接 open(...cfg..., 'w')
        for node in _ast.walk(tree):
            if isinstance(node, _ast.Call) and _writes_cfg(node):
                hit = True
                break
        if hit:
            gens.append(f)
            continue

        # ② 变量间接：VAR = <含 cfg>，VAR 被用作写 open 的第 1 参数
        var_names = set()
        for node in _ast.walk(tree):
            if isinstance(node, _ast.Assign) and isinstance(node.value, _ast.AST):
                if _path_matches(node.value, cfg):
                    for t in node.targets:
                        if isinstance(t, _ast.Name):
                            var_names.add(t.id)
            elif isinstance(node, _ast.AnnAssign) and node.value is not None:
                if _path_matches(node.value, cfg):
                    if isinstance(node.target, _ast.Name):
                        var_names.add(node.target.id)
        if var_names:
            for node in _ast.walk(tree):
                if not isinstance(node, _ast.Call):
                    continue
                fn = node.func
                nm = fn.id if isinstance(fn, _ast.Name) else (
                    fn.attr if isinstance(fn, _ast.Attribute) else None)
                if nm != 'open' or not node.args:
                    continue
                a0 = node.args[0]
                # 第 1 参数是 var（Name）或含 var 的表达式
                refs = set()
                for n in _ast.walk(a0):
                    if isinstance(n, _ast.Name):
                        refs.add(n.id)
                if not (refs & var_names):
                    continue
                mode = _mode_of(node)
                if mode and any(c in mode for c in 'wax'):
                    hit = True
                    break
        if hit:
            gens.append(f)
            continue

        # ③ json.dump(obj, open(...cfg...,'w'))
        for node in _ast.walk(tree):
            if not isinstance(node, _ast.Call):
                continue
            fn = node.func
            nm = fn.id if isinstance(fn, _ast.Name) else (
                fn.attr if isinstance(fn, _ast.Attribute) else None)
            if nm != 'dump':
                continue
            # json.dump 的第 2 参数若是 open 调用
            if len(node.args) >= 2 and isinstance(node.args[1], _ast.Call):
                if _writes_cfg(node.args[1]):
                    hit = True
                    break
        if hit:
            gens.append(f)
            continue

        # ④ VAR -> add_argument(default=VAR) -> write(args.ATTR)
        #    build_skin_words.py 的 DEF_VOICE 只读用（--voice），不能算 skin_voice 的写入者
        arg_attr = set()
        for node in _ast.walk(tree):
            if not isinstance(node, _ast.Call):
                continue
            fn = node.func
            nm = fn.id if isinstance(fn, _ast.Name) else (
                fn.attr if isinstance(fn, _ast.Attribute) else None)
            if nm != 'add_argument' or not node.args:
                continue
            opt = None
            for c in _strs(node.args[0]):
                if c.startswith('--'):
                    opt = c[2:].replace('-', '_')
                    break
            if not opt:
                continue
            for kw in node.keywords:
                if kw.arg == 'default':
                    refs = set()
                    for n in _ast.walk(kw.value):
                        if isinstance(n, _ast.Name):
                            refs.add(n.id)
                    if refs & var_names:
                        arg_attr.add(opt)
        if arg_attr:
            for node in _ast.walk(tree):
                if not isinstance(node, _ast.Call):
                    continue
                fn = node.func
                nm = fn.id if isinstance(fn, _ast.Name) else (
                    fn.attr if isinstance(fn, _ast.Attribute) else None)
                if nm != 'open' or not node.args:
                    continue
                attrs = set()
                for n in _ast.walk(node.args[0]):
                    if isinstance(n, _ast.Attribute) and isinstance(n.value, _ast.Name) \
                       and n.value.id in ('args', 'a', 'ARGS'):
                        attrs.add(n.attr)
                if not (attrs & arg_attr):
                    continue
                mode = _mode_of(node)
                if mode and any(c in mode for c in 'wax'):
                    hit = True
                    break
        if hit:
            gens.append(f)
            continue

        # ⑤ VAR 传给函数，函数内语义相关的形参被写
        #    extract_cv_voice.py: DEF_MAP -> run(..., a.map or DEF_MAP, ...)
        #                         def run(..., map_path, ...) -> open(map_path,'w')
        cfg_stem = cfg[:-5] if cfg.endswith('.json') else cfg
        cfg_words = set(w for w in re.split(r'[_.]', cfg_stem) if len(w) >= 3)
        called_with_var = False
        for node in _ast.walk(tree):
            if not isinstance(node, _ast.Call):
                continue
            allargs = list(node.args) + [k.value for k in node.keywords]
            for a in allargs:
                refs = set()
                for n in _ast.walk(a):
                    if isinstance(n, _ast.Name):
                        refs.add(n.id)
                if refs & var_names:
                    called_with_var = True
                    break
            if called_with_var:
                break
        if called_with_var:
            var_words = set()
            for vn in var_names:
                var_words |= set(w for w in re.split(r'[_.]', vn.lower()) if len(w) >= 3)
            for node in _ast.walk(tree):
                if not isinstance(node, _ast.FunctionDef):
                    continue
                for x in node.args.args:
                    pn = x.arg
                    if pn == 'self':
                        continue
                    pn_w = set(w for w in re.split(r'[_.]', pn.lower()) if len(w) >= 3)
                    related = bool(pn_w & cfg_words) or bool(pn_w & var_words) \
                        or any(w in pn.lower() for w in cfg_words)
                    if not related:
                        continue
                    for sub in _ast.walk(node):
                        if not isinstance(sub, _ast.Call):
                            continue
                        fn = sub.func
                        nm = fn.id if isinstance(fn, _ast.Name) else (
                            fn.attr if isinstance(fn, _ast.Attribute) else None)
                        if nm != 'open' or not sub.args:
                            continue
                        refs2 = set()
                        for n in _ast.walk(sub.args[0]):
                            if isinstance(n, _ast.Name):
                                refs2.add(n.id)
                        if pn not in refs2:
                            continue
                        mode = _mode_of(sub)
                        if mode and any(c in mode for c in 'wax'):
                            hit = True
                            break
                    if hit:
                        break
                if hit:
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
    # ═══ 判据（2026-12-09 第二次修正，审核发现 10 条误报）═══
    # ## 第一版错在哪
    # ```
    # WRITE_OPS = re.compile(r"open\([^)]*['\"][wa]\+?['\"]|json\.dump|\.write\(|write_text")
    # `open\([^)]*` 的 [^)]* 遇 os.path.join( 的第一个 ) 就停
    # ⇒ 永远看不到后面的 'w'
    # ⇒ 主力形态 open(os.path.join(P.ROOT,'.diag','x.json'),'w') 全部 MISS
    # ⇒ 残留 10 条真写操作被当成依赖
    # ```
    # ## 新判据：括号配平后看 open 的 mode 参数
    def _is_write_stmt(line):
        """判断该行是否有写操作（括号配平，能穿透 os.path.join）。"""
        for m in re.finditer(r'\bopen\s*\(', line):
            # 从 open( 之后开始，数括号找匹配的 )
            i = m.end()
            depth = 1
            buf = []
            while i < len(line) and depth > 0:
                c = line[i]
                if c == '(':
                    depth += 1
                elif c == ')':
                    depth -= 1
                    if depth == 0:
                        break
                buf.append(c)
                i += 1
            inner = ''.join(buf)
            # mode 参数：最后一个逗号后的部分（或整个 inner 若不是 join 形式）
            mode_part = inner.rsplit(',', 1)[-1] if ',' in inner else ''
            if re.search(r"['\"][wax]", mode_part):
                return True
        if re.search(r'\bjson\.dump\s*\(', line):
            return True
        if re.search(r'\.write\s*\(', line):
            return True
        if 'write_text' in line:
            return True
        return False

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
            if not READ_OPS.search(ln):
                continue
            # 纯写（无读语义）⇒ 不算依赖
            is_write = _is_write_stmt(ln)
            is_read = bool(re.search(r'\b(json\.load|json\.loads|isfile|isdir|exists|glob|listdir)\s*\(', ln)) \
                or re.search(r'\bopen\s*\(', ln) and not is_write
            if is_write and not is_read:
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
            # 🔴 2026-12-10：真孤儿 = 总数 - 白名单豁免数
            'orphan_real': len([x for x in orph_gen if not x.get('exempt')]),
            'configs_not_in_pipeline': len([x for x in orph_cfg
                                            if x.get('status') == 'NOT_IN_PIPELINE']),
            'configs_partial': len([x for x in orph_cfg
                                    if x.get('status') == 'PARTIAL']),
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
    ICON = {'OK': '✅ 在管道', 'PARTIAL': '⚠️ 部分在管道',
            'NOT_IN_PIPELINE': '❌ 不在管道',
            'NO_WRITER': '❌ 无写入点', 'MISSING_ON_DISK': '❌ 磁盘缺失'}
    for x in orph_cfg:
        g = ','.join(x.get('generators') or [])[:32]
        print('  %-26s %-18s %s' % (x['config'], ICON.get(x['status'], x['status']), g))
        ow = x.get('orphan_writers') or []
        if ow:
            print('    %-18s 孤儿写入者（不在管道）: %s' % ('', ', '.join(ow[:4])))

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
    _og = s['orphan_generators']
    _or = s.get('orphan_real', _og)
    _oe = _og - _or
    print('汇总：孤儿生成器 %d（真 %d，豁免 %d）｜ 配置不在管道 %d ｜ 配置无写入点 %d ｜ .diag 依赖 %d 行'
          % (_og, _or, _oe,
             s['configs_not_in_pipeline'], s['configs_no_generator'],
             s['diag_dependencies']))
    bad = (s.get('orphan_real', s['orphan_generators']) or s['configs_not_in_pipeline']
           or s['configs_no_generator'] or s['diag_dependencies'])
    print('结论：%s' % ('有缺口需补' if bad else '无缺口'))
    print('=' * 74)
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
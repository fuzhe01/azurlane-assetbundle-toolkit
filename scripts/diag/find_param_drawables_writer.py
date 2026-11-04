#!/usr/bin/env python3
"""找「全量参数 → drawable」映射的生成源（写 param_drawables.json 的脚本）。

## 背景（我造成的回退）
我跑了 `build_param_drawables.py --probe`，它**只探测装扮参数**（`costume_params_of(mk)`），
于是产物从 **5.2MB / 350 键每模型** 缩到 **96KB / 13 键**。
那 350 个通用键（`All_X` / `BG_White*` / `BrokenHair_*` / `ParamAngleX` …）**全部丢失**。

## 要回答
1. 350 个通用键由哪个脚本生成？
2. 能否重建？
3. 若不能，影响面有多大（前端只在 2 处用 PARAM_DRAWABLES）
"""
import glob
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'

print('=' * 90)
print('找「写 param_drawables.json」的脚本')
print('=' * 90)

cands = []
for f in glob.glob(os.path.join(ROOT, 'scripts', '**', '*.py'), recursive=True):
    try:
        s = open(f, encoding='utf-8', errors='ignore').read()
    except Exception:
        continue
    # 写文件的迹象
    writes = ('param_drawables' in s and
              re.search(r"open\([^)]*param_drawables", s) is not None or
              re.search(r"DST\s*=\s*os\.path\.join\([^)]*param_drawables", s) is not None)
    if 'param_drawables' not in s:
        continue
    # 判断：是否写文件
    is_writer = bool(re.search(r"json\.dump\([^)]*\)", s)) and 'param_drawables' in s
    if is_writer:
        # 判断探测范围：只装扮 vs 全参数
        only_costume = 'costume_params_of' in s or 'costume_params.json' in s
        all_params = ('全部参数' in s or 'allParams' in s or '582' in s or
                      'getParameterCount' in s or 'parameters.ids' in s)
        cands.append((os.path.relpath(f, ROOT), only_costume, all_params))

print(f'\n  {"文件":<52}{"含costume":<12}{"含全参数":<10}')
for rel, oc, ap in sorted(cands):
    print(f'  {rel:<52}{str(oc):<12}{str(ap):<10}')

print()
print('=' * 90)
print('【结论】')
print('=' * 90)
full = [c for c in cands if c[2] and not c[1]]
print(f'  「全参数且不含 costume 过滤」的候选: {len(full)} 个')
for rel, _, _ in full:
    print(f'    {rel}')
if not full:
    print('  ⇒ **没有**现成的全参数生成脚本 ⇒ 350 个通用键是历史产物，当前无脚本可重建')
    print('     （前端只在 2 处用 PARAM_DRAWABLES：装扮热区 3921、参数面板 fan-in 6227）')
    print('     ⇒ 装扮热区功能不受影响（用 13 个装扮键就够）')
    print('     ⇒ 只有面板的「驱动件数」显示会缺数据')

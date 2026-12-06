#!/usr/bin/env python3
"""判断一个巨型函数「该不该拆」——三条量化判据。

背景（2026-12-07）：renderLive2D 拆分工程做了 13 批、迁出 51 个函数后，
对剩余核心循环（play 470 行 / stateApply 1383 行 / paramExec 580 行）做决策。
结论是**不该拆**，依据是下面三条可复现的量化判据，不是"感觉风险高"。

判据：
  C1 引用面      —— 外部引用数。>=20 视为中枢，整体迁移牵动面过大。
  C2 编排密度    —— 函数体内「调用已拆模块函数次数 / 行数」。
                    低（<0.01）说明它是**逻辑层**不是编排层：大量 if 承载真源语义，
                    拆出去只是搬家不减少复杂度。
  C3 内部可复用性 —— 内部 const/函数里，**IIFE（就地快照，捕获局部上下文）**
                    与**真函数（可独立调用）**的比例。
                    IIFE 占多数 ⇒ 没有可安全抽出的子块。

用法：
  py -3 scripts/diag/assess_split_candidate.py play stateApply paramExec
  py -3 scripts/diag/assess_split_candidate.py --all      # 扫全 renderLive2D 内部函数
"""
import argparse
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, 'gallery_src', 'index.html')

# 已拆出的函数（用于算"编排密度"）——新增模块时在这里补名
EXTRACTED = [
    'triIn', 'triArea', 'geomOf', 'visOf', 'hitAll', 'dpIndexOf', 'hitAt',
    '_coolTick', '_coolBlocked', '_coolMark', '_coolRelease', '_coolClear',
    '_gateSets', '_gateFor', '_gateBlocked', 'l2ClickFxInit', 'l2ClickFxBurst',
    'triOf', 'renderOrders', 'inTriV',
    'splitCfg', 'splitCalib', 'splitScreenX', 'splitMaskUsers', 'calibBoxOf',
    'splitMaskOf', 'splitHitAt', 'splitMove', 'setParamSmooth',
    'curveId', 'normalizeCurveTargetOrder', '_l2bez', '_l2SampleCurve',
    '_type3NeedMs', 'rectOf', 'inView',
    '_partStepRows', '_delayedGroups', '_reactPosRows', 'relRowsForDraw',
    'targetValueSet', 'targetValueGet', 'targetValueDel',
    '_relStateOf', '_relSV', '_relFix', '_relRawTarget',
    'relStart', 'relMove', 'relRelease', '_relRowsOf',
]


def load():
    return io.open(SRC, encoding='utf-8').read().split('\n')


# 只认「函数」声明，不认普通变量赋值：
#   const f = (…) => …  /  const f = function (…  /  function f(…
# ⚠️ 早期版本用 `(?:const|let)\s+(\w+)` 把 `let lastGroup=null` 也当成函数
#    ⇒ 全量扫描报出一堆"65 行的 lastGroup"，全是变量。2026-12-07 阴性对照暴露。
DECL_PATTERNS = [
    re.compile(r'^\s{4}(?:const|let)\s+(\w+)\s*=\s*(?:async\s*)?(?:function\s*\(|\([^)]*\)\s*=>|\w+\s*=>)'),
    re.compile(r'^\s{4}(?:async\s+)?function\s+(\w+)\s*\('),
]


def decl(lines, name):
    for i, l in enumerate(lines):
        for pat in DECL_PATTERNS:
            m = pat.match(l)
            if m and m.group(1) == name:
                return i
    return None


def brace_end(lines, start, limit=None):
    """花括号配对（忽略注释/字符串/模板串）。limit 省略 = 扫到文件末尾。"""
    depth = 0; started = False
    in_block = False; in_tmpl = False; in_str = None
    end = min(len(lines), start + (limit or len(lines)))
    for i in range(start, end):
        line = lines[i]; j = 0
        while j < len(line):
            c = line[j]; nxt = line[j + 1] if j + 1 < len(line) else ''
            if in_block:
                if c == '*' and nxt == '/': in_block = False; j += 2; continue
                j += 1; continue
            if in_tmpl:
                if c == '`': in_tmpl = False
                elif c == '\\': j += 2; continue
                j += 1; continue
            if in_str:
                if c == '\\': j += 2; continue
                if c == in_str: in_str = None
                j += 1; continue
            if c == '/' and nxt == '*': in_block = True; j += 2; continue
            if c == '/' and nxt == '/': break
            if c == '`': in_tmpl = True; j += 1; continue
            if c in ('"', "'"): in_str = c; j += 1; continue
            if c == '{': depth += 1; started = True
            elif c == '}':
                depth -= 1
                if started and depth == 0: return i
            j += 1
    return None


def assess(lines, name):
    d = decl(lines, name)
    if d is None:
        return None
    e = brace_end(lines, d)
    if e is None:
        return None
    body = '\n'.join(lines[d:e + 1])
    span = e - d + 1

    # 占位检测：已迁走的函数在页面上只剩一行注释（如 `/* xxx 已迁入 a.js */`）
    code_only = re.sub(r'/\*.*?\*/', '', body, flags=re.S)
    code_only = re.sub(r'//[^\n]*', '', code_only)
    code_only = code_only.strip()
    if len(code_only) < 40 and '已迁入' in body:
        return {'name': name, 'from': d + 1, 'to': e + 1, 'span': span,
                'refs': 0, 'calls': 0, 'density': 0.0,
                'iifes': 0, 'inner_fns': 0, 'reusable': 0, 'ifs': 0,
                'placeholder': True}

    # C1 引用面（排除声明行）
    refs = 0
    for i, l in enumerate(lines):
        if i == d:
            continue
        refs += len(re.findall(r'(?<![\w$.])' + re.escape(name) + r'(?![\w$])', l))

    # C2 编排密度
    calls = 0
    for fn in EXTRACTED:
        calls += len(re.findall(r'(?<![\w$.])' + re.escape(fn) + r'\s*\(', body))
    density = calls / max(1, span)

    # C3 内部 IIFE vs **真可复用函数**
    # ⚠️ 只认「值是函数」的声明。早期版本把 `const m2 = …` 这类局部变量
    #    也算成"可复用子函数" ⇒ stateTick（99 行/每帧主循环）被判「可拆」，
    #    而它内部的 9 个"子函数"全是局部变量。2026-12-07 阴性对照暴露。
    iifes = len(re.findall(r'\(\(\s*\)\s*=>', body))
    FN_DECL = (r'(?:\n\s{8,14}(?:const|let)\s+\w+\s*=\s*(?:async\s*)?'
               r'(?:function\s*\(|\([^)]*\)\s*=>|\w+\s*=>)'
               r'|\n\s{8,14}function\s+\w+\s*\()')
    inner_fns = len(re.findall(FN_DECL, body))
    reusable = max(0, inner_fns - iifes)

    # 额外：控制流密度（说明是不是"大量语义分支"）
    ifs = len(re.findall(r'\bif\s*\(', body))

    return {
        'name': name, 'from': d + 1, 'to': e + 1, 'span': span,
        'refs': refs, 'calls': calls, 'density': density,
        'iifes': iifes, 'inner_fns': inner_fns, 'reusable': reusable,
        'ifs': ifs, 'placeholder': False,
    }


def verdict(r):
    """三条判据合成的建议。

    ⚠️ 顺序硬性：**短函数先按引用判**。
       早期版本把「内部 0 个可复用函数」当否决条件，结果 2 行的 `sliderBegin`
       （0 引用、完全可拆）被判「不拆」——小函数压根不需要内部子函数。
       （这条是 2026-12-07 阴性对照暴露的：判据没有区分力等于没有判据。）
    """
    if r.get('placeholder'):
        return '跳过', '页面上只剩占位注释（已迁走）'
    # ① 短函数：只看引用面（小函数不需要内部子函数）
    if r['span'] < 50:
        if r['refs'] <= 3:
            return '可拆', f"{r['span']} 行 / 引用 {r['refs']} ⇒ 短函数直接搬"
        return '慎拆', f"{r['span']} 行但引用 {r['refs']} ⇒ 调用点多"
    # ② 长函数：中枢一律不拆
    if r['refs'] >= 20:
        return '不拆', f"引用 {r['refs']} 处（中枢）⇒ 整体迁移牵动面过大"
    # ③ 长函数的「逻辑层」判定：分支多 + 内部无可复用子块 ⇒ 拆了只是搬家
    if r['reusable'] == 0:
        return '不拆', (f"{r['span']} 行 / {r['ifs']} 个语义分支 / "
                       f"可复用子函数 0（{r['iifes']} 个 IIFE）⇒ 长逻辑体，无高内聚子块")
    # ④ 只有同时满足「引用低 + 有真可复用子块 + 有编排行为」才建议拆
    if r['density'] > 0 and r['reusable'] >= 1:
        return '可拆', f"引用 {r['refs']} / 密度 {r['density']:.3f} / 可复用子函数 {r['reusable']}"
    return '不拆', (f"{r['span']} 行 / 引用 {r['refs']} / 密度 {r['density']:.4f} "
                   f"⇒ 无编排支撑，拆了只是搬家")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('names', nargs='*', help='函数名（省略则用内置核心循环清单）')
    ap.add_argument('--all', action='store_true', help='扫 renderLive2D 全部内部函数')
    a = ap.parse_args()

    lines = load()
    names = a.names or ([] if a.all else ['play', 'stateApply', 'paramExec'])

    if a.all:
        # 扫全 renderLive2D 内部
        start = next(i for i, l in enumerate(lines) if l.strip().startswith('async function renderLive2D'))
        end = brace_end(lines, start)
        names = []
        for i in range(start, end or start + 1):
            for pat in DECL_PATTERNS:
                m = pat.match(lines[i])
                if m:
                    names.append(m.group(1))
                    break

    print(f'{"函数":24s} {"行":>5s} {"引用":>5s} {"密度":>7s} {"if":>4s} {"IIFE":>5s}  判定')
    print('-' * 96)
    for nm in names:
        r = assess(lines, nm)
        if r is None:
            print(f'{nm:24s} 未找到')
            continue
        v, why = verdict(r)
        print(f"{nm:24s} {r['span']:>5d} {r['refs']:>5d} {r['density']:>7.4f} "
              f"{r['ifs']:>4d} {r['iifes']:>5d}  [{v}] {why}")

    print('\n判据说明：')
    print('  C1 引用面 >=20 ⇒ 中枢，整体迁移牵动面过大')
    print('  C2 编排密度 <0.01 且有 >=10 个语义分支 ⇒ 逻辑层，拆了只是搬家')
    print('  C3 IIFE 多 / 可复用子函数 0 ⇒ 无子块可抽（IIFE 捕获局部上下文）')
    return 0


if __name__ == '__main__':
    sys.exit(main())
#!/usr/bin/env python3
"""核查 `assess_split_candidate.py --all` 报「可拆」候选的**外部状态依赖数**。

为什么需要（2026-12-07 第十七批教训）：
`assess_split_candidate.py` 的短函数判据只看「行数 <50 且 引用 ≤3」，
**没统计外部状态依赖** ⇒ 把 `stepSeqAll`(10 行/8 状态)、`l2SetPaused`(13 行/14 状态)
判成「可拆」。拆它们要注入 8~14 个 getter/setter，注入代码量远超被迁代码。

判据（本脚本产出）：
  外部状态依赖 0-2  ⇒ 真可拆
  3-4              ⇒ 可拆，需少量注入
  ≥5               ⇒ 不拆（注入成本 > 收益）

用法：
  py -3 scripts/diag/check_split_deps.py            # 跑 assess --all 并核查
  py -3 scripts/diag/check_split_deps.py <fn> ...   # 只核查指定函数
"""
import io
import os
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
P = os.path.join(ROOT, 'gallery_src', 'index.html')

# 已迁出的函数（页面上只剩绑定/占位 —— 扫描要跳过）
EXTRACTED = set('''triIn triArea geomOf visOf hitAll dpIndexOf hitAt
_coolTick _coolBlocked _coolMark _coolRelease _coolClear
_gateSets _gateFor _gateBlocked
l2ClickFxInit l2ClickFxBurst
triOf renderOrders inTriV
splitCfg splitCalib splitScreenX splitMaskUsers calibBoxOf splitMaskOf splitHitAt splitMove
setParamSmooth
curveId normalizeCurveTargetOrder _l2bez _l2SampleCurve
_type3NeedMs rectOf inView
_partStepRows _delayedGroups _reactPosRows relRowsForDraw
targetValueSet targetValueGet targetValueDel
_relStateOf _relSV _relFix _relRawTarget relStart relMove relRelease _relRowsOf
_drawsOfGroup _idleNumOf prange
_releaseGroup _lookWrite _lookValsNow _gyroValsNow
stepSeqAll l2SetPaused
l2AmbientGroupsOf l2LoadAmbientCurves l2AmbientTick l2MountAmbient
l2RingTick l2PaletteMount l2PaletteTick l2PaletteCycle l2CarryLoad l2CarryApply
_rowUsable _type3RowsOf _type3DownEnd _type1Judge
stateIsSlider sliderBegin sliderMove sliderEnd normHit'''.split())

# JS 关键字与内置/方法名（排除）
JSWORDS = set('''const let var function return if else for of in while new typeof await
true false undefined null this class extends super try catch finally break continue
switch case default throw yield static get set async import export
length push map filter reduce forEach indexOf includes join split slice sort reverse
toLowerCase toUpperCase trim parseInt parseFloat isFinite isNaN Number String Boolean
Object Array JSON Math Date console setTimeout setInterval clearTimeout clearInterval
performance location navigator window document fetch Response Promise
encodeURIComponent decodeURIComponent encodeURI decodeURI Error RegExp Map Set WeakMap
getBoundingClientRect addEventListener removeEventListener appendChild removeChild
createElement getElementsByClassName querySelector querySelectorAll
hasOwnProperty keys values entries defineProperty freeze assign
toString valueOf toFixed prototype constructor name
apply call bind concat splice pop shift unshift
resolve reject all race then'''.split())

DECL = [
    re.compile(r'^\s{4}(?:const|let)\s+(\w+)\s*=\s*(?:async\s*)?(?:function\s*\(|\([^)]*\)\s*=>|\w+\s*=>)'),
    re.compile(r'^\s{4}(?:async\s+)?function\s+(\w+)\s*\('),
]


def load():
    return io.open(P, encoding='utf-8').read().split('\n')


def find_fn(lines, name):
    for i, l in enumerate(lines):
        for pat in DECL:
            m = pat.match(l)
            if m and m.group(1) == name:
                return i
    return None


def brace_end(lines, start, limit=400):
    depth = 0; started = False
    for i in range(start, min(start + limit, len(lines))):
        for ch in lines[i]:
            if ch == '{': depth += 1; started = True
            elif ch == '}':
                depth -= 1
                if started and depth == 0:
                    return i
    return None


def analyze(lines, name):
    d = find_fn(lines, name)
    if d is None:
        return None, set()
    e = brace_end(lines, d)
    if e is None:
        return None, set()
    body = '\n'.join(lines[d:e + 1])

    locals_ = set()
    for m in re.finditer(r'(?:const|let|var)\s+([A-Za-z_$][\w$]*)', body):
        locals_.add(m.group(1))
    for m in re.finditer(r'function\s+([A-Za-z_$][\w$]*)\s*\(', body):
        locals_.add(m.group(1))
    for m in re.finditer(r'\(([^)]*)\)\s*=>', body):
        for p in m.group(1).split(','):
            p = p.strip().split('=')[0].strip()
            if p and re.match(r'^[A-Za-z_$]', p):
                locals_.add(p)
    for m in re.finditer(r'function\s*\w*\s*\(([^)]*)\)', body):
        for p in m.group(1).split(','):
            p = p.strip().split('=')[0].strip()
            if p and re.match(r'^[A-Za-z_$]', p):
                locals_.add(p)

    # C5 闭包变量写入：赋值目标不在其中局部声明（如 clampPan 写 ox/oy、onWheel 写 z/ox/oy）
    # ⚠️ 早期版本只统计「外部标识符引用」，漏了这条 ⇒ 把写闭包变量的函数报成「0 依赖可拆」。
    c5 = set()
    for m in re.finditer(r'(?:^|\s)(?:let|var)?\s*([A-Za-z_$][\w$]*)\s*(?:=|(?<![.\w])\+=|(?<![.\w])-=)', body):
        nm = m.group(1)
        if nm in locals_:
            continue
        if nm in ('true','false','null','undefined','this'):
            continue
        if re.match(r'^(const|let|var|function|return|if|else|for|while|new|of|in|await|typeof|catch|try|switch|case|default|throw|class|extends|super|static|get|set|async|import|export|as|from)$', nm):
            continue
        c5.add(nm)

    refs = set()
    for m in re.finditer(r'\b([A-Za-z_$][\w$]*)\b', body):
        nm = m.group(1)
        if nm in locals_ or nm in EXTRACTED or nm in JSWORDS:
            continue
        # 疑似页面状态：_ 开头 / 全大写 / __l2 开头
        if nm.startswith('__l2') or (nm.startswith('_') and len(nm) > 1) \
           or (nm.isupper() and len(nm) >= 3):
            refs.add(nm)
    return (e - d + 1), refs, c5


def main():
    args = sys.argv[1:]
    lines = load()
    if args:
        cands = args
    else:
        out = subprocess.run([sys.executable,
                              os.path.join(ROOT, 'scripts', 'diag', 'assess_split_candidate.py'),
                              '--all'],
                             capture_output=True, text=True, encoding='utf-8').stdout
        cands = [l.split()[0] for l in out.split('\n') if '[可拆]' in l]

    print(f'{"函数":24s} {"行":>4s} {"状态数":>5s} {"写入":>5s}  判定   依赖')
    print('-' * 100)
    groups = {'真可拆(0-2)': [], '可拆需注入(3-4)': [], '不拆(>=5)': []}
    for name in cands:
        span, refs, c5 = analyze(lines, name)
        if span is None:
            print(f'{name:24s} 未找到（可能已迁走）')
            continue
        n = len(refs)
        if n <= 2 and len(c5) <= 1:
            verdict = '真可拆'; groups['真可拆(0-2)'].append(name)
        elif n <= 4 and len(c5) <= 2:
            verdict = '可拆需注入'; groups['可拆需注入(3-4)'].append(name)
        else:
            verdict = '不拆'; groups['不拆(>=5)'].append(name)
        print(f'{name:24s} {span:>4d} {n:>5d} {len(c5):>5d}  {verdict:9s} {", ".join(sorted(refs)[:5])}')

    print()
    for k, v in groups.items():
        print(f'{k}: {len(v)} 个')
        if v:
            print('   ' + ', '.join(v))
    return 0


if __name__ == '__main__':
    sys.exit(main())
#!/usr/bin/env python3
"""找出「merge 解决冲突时被整行吃掉」的函数/变量定义。

原理（比启发式扫未定义标识符准得多）：
  差集 = 定义集(merge 前本地父提交) - 定义集(merge 后)
  再看这些名字在 merge 后是否仍被调用 ⇒ 仍在用 = 确认丢失（会 ReferenceError）

用法：
  py -3 scripts/diag/check_merge_lost_defs.py                 # 默认 5d9ac30 vs c9fda22
  py -3 scripts/diag/check_merge_lost_defs.py <after> <before>
"""
import io
import os
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'

DEF_PATTERNS = [
    re.compile(r'\b(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*='),
    re.compile(r'\b(?:async\s+)?function\s+([A-Za-z_$][\w$]*)\s*\('),
    re.compile(r'\bclass\s+([A-Za-z_$][\w$]*)\b'),
    re.compile(r'^\s{4,}([A-Za-z_$][\w$]*)\s*=\s*(?:async\s*)?(?:function\s*\(|\()',
               re.M),
]

CALL_KEYWORDS = {
    'if', 'for', 'while', 'switch', 'catch', 'return', 'typeof', 'new',
    'function', 'await', 'delete', 'void', 'yield', 'in', 'of', 'instanceof',
    'do', 'else', 'try', 'finally', 'throw', 'case', 'default', 'var',
    'const', 'let', 'class', 'extends', 'super', 'this', 'async',
}


def show(rev, path='gallery_src/index.html'):
    r = subprocess.run(['git', 'show', f'{rev}:{path}'], cwd=ROOT,
                       capture_output=True, text=True,
                       encoding='utf-8', errors='replace')
    return r.stdout


def defs_of(text):
    out = set()
    for pat in DEF_PATTERNS:
        for m in pat.finditer(text):
            out.add(m.group(1))
    return out


def calls_of(text):
    out = {}
    for m in re.finditer(r'(?<![.\w$])([A-Za-z_$][\w$]*)\s*\(', text):
        nm = m.group(1)
        if nm in CALL_KEYWORDS:
            continue
        line = text[:m.start()].count('\n') + 1
        out.setdefault(nm, []).append(line)
    return out


def main():
    after = sys.argv[1] if len(sys.argv) > 1 else '5d9ac30'
    before = sys.argv[2] if len(sys.argv) > 2 else 'c9fda22'
    worktree = '--worktree' in sys.argv

    tex_b = show(before)
    if worktree:
        # 用工作区当前文件（页面 + 所有模块）作为 after 侧
        parts = []
        page = os.path.join(ROOT, 'gallery_src', 'index.html')
        parts.append(io.open(page, encoding='utf-8', errors='replace').read())
        mdir = os.path.join(ROOT, 'gallery_src')
        for f in sorted(os.listdir(mdir)):
            if f.startswith('l2d_') and f.endswith('.js'):
                parts.append(io.open(os.path.join(mdir, f),
                                     encoding='utf-8', errors='replace').read())
        tex_a = '\n'.join(parts)
        after = '工作区（页面+模块）'
    else:
        tex_a = show(after)
    if not tex_b or not tex_a:
        print('[FAIL] 取不到版本内容'); return 2

    db, da = defs_of(tex_b), defs_of(tex_a)
    lost = sorted(db - da)
    calls = calls_of(tex_a)

    print(f'对比: {before[:7]} -> {after[:7]}')
    print(f'定义数: {len(db)} -> {len(da)}  （消失 {len(lost)}）')
    print()

    confirmed = []   # 丢了但还在用 ⇒ 会炸
    benign = []      # 丢了且没人用 ⇒ 只是换了实现
    for nm in lost:
        if nm in calls:
            confirmed.append((nm, calls[nm]))
        else:
            benign.append(nm)

    if confirmed:
        print(f'🔴 确认丢失（定义消失但仍在调用）: {len(confirmed)} 个')
        for nm, lines in confirmed:
            print(f'   {nm:30s} 调用 {len(lines):3d} 次  行 {lines[:6]}'
                  + (' …' if len(lines) > 6 else ''))
        print()
        print('ℹ️ 这是「该 merge 当时」的历史对比；若这些定义后来已补回，'
              '当前状态请用 --worktree 复查。')
    else:
        print('✅ 没有「丢了还在用」的定义')

    # 只在用且丢失的情况下算失败
    print()
    if benign and '--all' in sys.argv:
        print(f'ℹ️ 消失但无人调用（改名/移除）: {len(benign)} 个')
        print('   ' + ', '.join(benign[:40]) + (' …' if len(benign) > 40 else ''))

    return 1 if confirmed else 0


if __name__ == '__main__':
    sys.exit(main())
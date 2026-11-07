#!/usr/bin/env python3
"""S695 精确定位 WF-16 的 19 步脚本，逐项扫「时刻性判据」。

## 上一版的问题（S694）
```
从 WORKFLOWS.md 全文抓 `xxx.py` ⇒ 抓到 63 个（含 CG 导出 / Spine / BGM / 语音，与 WF-16 无关）
⇒ 4 处命中全在无关脚本上 ⇒ **扫描无效**
⇒ 根因：我按"文件里出现 xxx.py"抓，而不是按"WF-16 章节内的步骤表"抓
```

## 正确做法
```
WF-16 的 19 步由 `wf16_regression.py` 的 STEPS 表定义
⇒ 直接读那个表拿脚本名，不解析 markdown
```
"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
DIAG = os.path.join(ROOT, 'scripts', 'diag')
WF16 = os.path.join(DIAG, 'wf16_regression.py')

PATTERNS = [
    (r"samples\[\s*0\s*\]", "samples[0] 首采样"),
    (r"samples\[\s*-1\s*\]", "samples[-1] 末采样"),
    (r"\bfirst\s*[=:]", "first 变量"),
    (r"'first'", "first 字段"),
    (r"\.\s*get\(\s*['\"]plus['\"]", "plus 单点"),
    (r"==\s*0\.0\b", "浮点 == 0.0"),
]


def main():
    print('=' * 96)
    print('S695 精确定位 WF-16 的 19 步脚本')
    print('=' * 96)
    if not os.path.isfile(WF16):
        print('  FAIL: wf16_regression.py 不存在')
        return 1
    txt = io.open(WF16, encoding='utf-8', errors='ignore').read()
    lines = txt.split('\n')

    # 找 STEPS 定义
    scripts = []
    in_steps = False
    for i, l in enumerate(lines):
        if re.search(r'\bSTEPS\s*=', l):
            in_steps = True
        if in_steps:
            for m in re.findall(r"['\"]([A-Za-z0-9_]+\.py)['\"]", l):
                if m not in scripts:
                    scripts.append(m)
            # STEPS 结束：遇到顶格的非 STEPS 行且已收集到内容
            if scripts and l.strip() and not l.startswith((' ', '\t')) \
                    and 'STEPS' not in l:
                in_steps = False
    print('  STEPS 表里的脚本 %d 个:' % len(scripts))
    for s in scripts:
        ex = os.path.isfile(os.path.join(DIAG, s))
        print('    %-34s %s' % (s, '' if ex else '⚠️ 文件不存在'))

    print('')
    print('=' * 96)
    print('逐脚本扫「时刻性判据」（只看**作为断言条件**的单点采样）')
    print('=' * 96)
    total_assert = 0
    findings = []
    for s in scripts:
        p = os.path.join(DIAG, s)
        if not os.path.isfile(p):
            continue
        try:
            ls = io.open(p, encoding='utf-8', errors='ignore').read().split('\n')
        except Exception:
            continue
        hits = []
        for i, l in enumerate(ls):
            st = l.strip()
            if st.startswith('#'):
                continue
            for pat, label in PATTERNS:
                if re.search(pat, l):
                    # 判定是否"作为断言条件"：同一行或附近有 check/assert/ok=
                    ctx = ' '.join(ls[max(0, i - 2):i + 3])
                    is_assert = bool(re.search(
                        r'check\(|assert|ok\s*=|\.check\b', ctx))
                    hits.append((i + 1, label, st[:70], is_assert))
                    break
        if hits:
            findings.append((s, hits))
            total_assert += sum(1 for h in hits if h[3])

    for s, hits in findings:
        print('')
        print('  ### %s' % s)
        for ln, label, code, is_assert in hits[:12]:
            mark = '**断言**' if is_assert else '  仅打印'
            print('    L%-5d [%-8s] %-16s %s' % (ln, mark, label, code))
        if len(hits) > 12:
            print('    … 还有 %d 处' % (len(hits) - 12))

    print('')
    print('=' * 96)
    n_all = sum(len(h) for _, h in findings)
    print('命中 %d 个文件 / %d 处；其中**作为断言条件**的 %d 处'
          % (len(findings), n_all, total_assert))
    if total_assert == 0:
        print('')
        print('  ⇒ **WF-16 的 19 步里没有残留的时刻性判据**')
        print('     （第 15 步那条已在 S688 改成过程性判据）')
    print('=' * 96)
    return 0


if __name__ == '__main__':
    sys.exit(main())
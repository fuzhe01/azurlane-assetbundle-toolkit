#!/usr/bin/env python3
"""S694 审核 P0-③：扫 WF-16 的 19 步，找出所有「时刻性判据」。

## 审核指出的问题类别
```
我在第 15 步发现 `samples[0] < 终值` 是"时刻性判据" ⇒ 换成"过程性"才稳
⇒ 这是**一类**问题，不是一条：
   时刻性判据 = 依赖"恰好在这个时刻采样"
   过程性判据 = 依赖"整个过程中的不变式"

⇒ 必须扫一遍 WF-16 的 19 步，找出所有时刻性判据
   · 特征：`samples[N]` / `sleep(T)` 后取单点 / `first_xxx` / `xxx[0]`
⇒ 找到几个就得改几个 ⇒ 否则它们会**轮流偶发红**
```

## 本脚本
```
① 从 WORKFLOWS 里解析 WF-16 的 19 步 → 对应脚本文件
② 对每个脚本扫「时刻性判据」特征
③ 输出清单（文件名 + 行号 + 代码片段 + 风险等级）
```
"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
WF = os.path.join(ROOT, 'docs', 'WORKFLOWS.md')
DIAG = os.path.join(ROOT, 'scripts', 'diag')

# 时刻性判据的特征（正则）
PATTERNS = [
    (r"samples\[0\]", 'samples[0] 首采样'),
    (r"samples\[-1\]", 'samples[-1] 末采样'),
    (r"samples\[1\]", 'samples[1]'),
    (r"\bfirst\b\s*[=:]", 'first_xxx 变量'),
    (r"'first'", "'first' 字段"),
    (r"\bplus\b", "plus 单点"),
    (r"~= 0\.0[0-9]\b", '浮点等值比较（无容差）'),
    (r"== *0\.0\b", '浮点 == 0.0'),
]


def find_wf16_scripts():
    """从 WORKFLOWS.md 解析 WF-16 的步骤 → 脚本名"""
    if not os.path.isfile(WF):
        return []
    txt = io.open(WF, encoding='utf-8', errors='ignore').read()
    i = txt.find('WF-16')
    if i < 0:
        return []
    # 取 WF-16 到下一个 WF- 之间的段
    j = txt.find('\n## ', i + 4)
    seg = txt[i:j if j > 0 else len(txt)]
    names = re.findall(r'([A-Za-z0-9_]+\.py)', seg)
    out = []
    for n in names:
        p = os.path.join(DIAG, n)
        if os.path.isfile(p) and n not in out:
            out.append(n)
    return out


def main():
    print('=' * 96)
    print('S694 扫 WF-16 19 步的时刻性判据')
    print('=' * 96)
    scripts = find_wf16_scripts()
    print('  从 WORKFLOWS 解析到 %d 个脚本' % len(scripts))
    for s in scripts:
        print('    %s' % s)
    if not scripts:
        # 退化：直接扫 diag 下所有 verify_*.py
        scripts = sorted(f for f in os.listdir(DIAG)
                         if f.startswith('verify_') and f.endswith('.py'))
        print('  ⚠️ WORKFLOWS 解析为空 ⇒ 退化扫描 verify_*.py（%d 个）'
              % len(scripts))

    print('')
    print('=' * 96)
    print('扫描结果（时刻性判据）')
    print('=' * 96)
    total = 0
    hits_by_file = []
    for s in scripts:
        p = os.path.join(DIAG, s)
        try:
            lines = io.open(p, encoding='utf-8', errors='ignore').read().split('\n')
        except Exception:
            continue
        hits = []
        for i, l in enumerate(lines):
            st = l.strip()
            if st.startswith('#'):
                continue
            for pat, label in PATTERNS:
                if re.search(pat, l):
                    hits.append((i + 1, label, st[:78]))
                    break
        if hits:
            hits_by_file.append((s, hits))
            total += len(hits)

    for s, hits in hits_by_file:
        print('')
        print('  ### %s（%d 处）' % (s, len(hits)))
        for ln, label, code in hits[:10]:
            print('    L%-5d [%-22s] %s' % (ln, label, code))
        if len(hits) > 10:
            print('    … 还有 %d 处' % (len(hits) - 10))

    print('')
    print('=' * 96)
    print('合计 %d 个文件、**%d 处**时刻性特征' % (len(hits_by_file), total))
    print('')
    print('注意：这些是**候选**，需逐个判定是否真的依赖单点时刻：')
    print('  · `samples[0] < 终值`      ⇒ **是**（第15步已验证会偶发）')
    print('  · `first = 0` 作为**阴性对照** ⇒ 不是（那是故意构造的单点）')
    print('  · `samples[0]` 只用于打印     ⇒ 不是（不参与判定）')
    print('⇒ 判据：只有「作为断言条件」的单点采样才是时刻性判据')
    print('=' * 96)
    return 0


if __name__ == '__main__':
    sys.exit(main())
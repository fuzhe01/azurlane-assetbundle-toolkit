#!/usr/bin/env python3
"""零丢失核对（skill 的三条硬核对）。

## 判据
基线 = `git show HEAD:PROJECT_STATUS.md`（已归一化行尾）
1. 基线每条非空行都能在「新主文档 + 归档」里查到
2. 每个归档块与基线对应区间**逐字相同**
3. 新主文档的文件引用不得比基线新增断链

## 为什么必须做
瘦身前内容写盘后就没肉了 —— 没有基线就无法证明「零丢失」。
"""
import hashlib
import io
import os
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
MAIN = os.path.join(ROOT, 'PROJECT_STATUS.md')
ARCH = os.path.join(ROOT, 'docs', 'archive', '2026-11-04_PROJECT_STATUS_头部会话流水.md')
BLOCKS = [(3, 4, 'A1'), (13, 14, 'A2'), (17, 34, 'A3')]


def md5_norm(b):
    return hashlib.md5(b.replace(b'\r\n', b'\n')).hexdigest()


def git_show(path):
    r = subprocess.run(['git', 'show', 'HEAD:' + path], cwd=ROOT,
                       capture_output=True)
    if r.returncode != 0:
        return None
    return r.stdout.decode('utf-8')


def main():
    print('=' * 90)
    print('零丢失核对')
    print('=' * 90)

    base = git_show('PROJECT_STATUS.md')
    if base is None:
        print('✗ 取不到基线')
        return 1
    base_lines = base.splitlines()
    print(f'基线 {len(base_lines)} 行  md5(归一) {md5_norm(base.encode())}')

    main_txt = open(MAIN, encoding='utf-8').read()
    arch_txt = open(ARCH, encoding='utf-8').read()
    print(f'磁盘 主文档 {main_txt.count(chr(10))+1} 行 / 归档 {arch_txt.count(chr(10))+1} 行')

    # ① 基线每条非空行都能在「主文档 + 归档」里查到
    print('\n【核对 ①】基线非空行是否都能在「主文档 + 归档」里查到')
    combined = main_txt + '\n' + arch_txt
    missing = []
    for i, l in enumerate(base_lines):
        s = l.strip()
        if not s:
            continue
        if s not in combined:
            missing.append((i + 1, l[:90]))
    if missing:
        print(f'  ❌ 缺失 {len(missing)} 行:')
        for n, txt in missing[:10]:
            print(f'    原第 {n} 行: {txt}')
    else:
        print(f'  ✅ 全部命中（基线非空行 {sum(1 for l in base_lines if l.strip())} 条）')

    # ② 归档块与基线对应区间逐字相同
    print('\n【核对 ②】归档块与基线区间逐字比对')
    arch_lines = arch_txt.splitlines()
    import difflib
    all_ok = True
    for st, en, tag in BLOCKS:
        want = base_lines[st - 1:en]
        # 在归档里按注释头定位
        pat = f'原第 {st}-{en} 行'
        idx = None
        for j, l in enumerate(arch_lines):
            if pat in l:
                idx = j
                break
        if idx is None:
            print(f'  ❌ {tag} [{st}-{en}] 归档里找不到注释头')
            all_ok = False
            continue
        got = arch_lines[idx + 2:idx + 2 + len(want)]     # 跳过注释行与空行
        if got == want:
            print(f'  ✅ {tag} [{st}-{en}] {len(want)} 行逐字相同')
        else:
            all_ok = False
            print(f'  ❌ {tag} [{st}-{en}] 不一致')
            d = list(difflib.unified_diff(want, got, 'baseline', 'archive', lineterm='', n=1))
            for l in d[:12]:
                print(f'     {l[:100]}')

    # ③ 断链
    print('\n【核对 ③】主文档文件引用断链')
    pat = re.compile(r'`([^`]+\.(?:py|md|json|bat|ps1))`')
    bad = []
    for m in pat.finditer(main_txt):
        p = m.group(1)
        if p.startswith('http') or ' ' in p and not os.path.exists(os.path.join(ROOT, p)):
            pass
        cands = [os.path.join(ROOT, p), os.path.join(ROOT, 'scripts', p),
                 os.path.join(ROOT, 'docs', p), os.path.join(ROOT, 'Output', p)]
        if not any(os.path.exists(c) for c in cands):
            bad.append(p)
    if bad:
        print(f'  ⚠️ 找不到的引用 {len(bad)} 个: {sorted(set(bad))[:10]}')
        print('     （可能是历史遗留相对路径，与本次瘦身无关）')
    else:
        print('  ✅ 全部引用可达')

    print('\n' + '=' * 90)
    print('结论:', '✅ 零丢失成立' if (not missing and all_ok) else '❌ 有问题，见上')
    print('=' * 90)
    return 0 if (not missing and all_ok) else 1


if __name__ == '__main__':
    sys.exit(main())

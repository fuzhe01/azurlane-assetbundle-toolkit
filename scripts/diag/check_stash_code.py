"""精确判定：stash 的 index.html 改动是否有**实质代码**漏合并。

## 上一版的问题
「stash 独有 209 行」包含了大量注释块 —— 后续提交把同一段注释**改写过**
（措辞/换行不同），逐行比对必然报「独有」，但语义相同。
⇒ 逐行集合比对无法区分「注释改写」与「代码漏合并」。

## 本版做法
只比对**非注释、非空**的实质代码行：
  ① 剥掉 /* */ 与 // 注释（保留代码骨架）
  ② 归一空白
  ③ 比对 stash 与 HEAD 的代码行集合

判据：
  · 实质代码 stash 独有 = 0 ⇒ 改动已完全并入，可 drop
  · > 0 ⇒ 逐条列出，人工看是不是真漏
"""
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

ROOT = r'D:\azurlane-assetbundle-toolkit'
F = 'gallery_src/index.html'


def git(*args):
    r = subprocess.run(['git'] + list(args), cwd=ROOT, capture_output=True)
    return r.stdout.decode('utf-8', 'replace'), r.returncode


def strip_comments(text):
    t = re.sub(r'/\*.*?\*/', '', text, flags=re.S)
    t = re.sub(r'^\s*//.*$', '', t, flags=re.M)
    # HTML 注释
    t = re.sub(r'<!--.*?-->', '', t, flags=re.S)
    return t


def code_lines(text):
    out = []
    for ln in strip_comments(text).split('\n'):
        s = re.sub(r'\s+', ' ', ln).strip()
        if s:
            out.append(s)
    return out


st, _ = git('show', 'stash@{0}:%s' % F)
hd, _ = git('show', 'HEAD:%s' % F)

st_code = code_lines(st)
hd_code = code_lines(hd)
hd_set = set(hd_code)

missing = [ln for ln in st_code if ln not in hd_set]

print('== stash@{0}:%s 实质代码比对 ==' % F)
print('  stash 代码行: %d' % len(st_code))
print('  HEAD  代码行: %d' % len(hd_code))
print('  stash 独有代码行: %d' % len(missing))
print()

if not missing:
    print('  ✅ 实质代码 0 行独有 ⇒ 改动已完全并入 HEAD，可安全 drop')
    print('     （209 行「独有」全部是注释块被后续提交改写了措辞）')
else:
    print('  ⚠️ 有 %d 行实质代码在 HEAD 里找不到：' % len(missing))
    for ln in missing[:40]:
        print('     %s' % ln[:130])
    if len(missing) > 40:
        print('     … 还有 %d 行' % (len(missing) - 40))

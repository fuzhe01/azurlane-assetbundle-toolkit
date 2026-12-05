"""确认 stash@{0} 的改动是否全部已在 HEAD 中（决定能否安全 drop）。

## 背景
本轮早前留了一个 stash（`accum-pool-wip-20261205`，2026-12-05 10:50），
含 3 个文件 395 行改动。此后有多个提交。需要确认：
  ① stash 里的每一处改动是否都能在 HEAD 找到
  ② 有没有 stash 独有、HEAD 缺失的内容（那就是漏合并）

## 判据（不靠行号，靠内容）
对 stash 版本与 HEAD 版本逐文件做「stash 相对其父提交的增删」检查：
  · stash 新增/修改的行，是否出现在 HEAD 里
  · 若 stash 的某行不在 HEAD ⇒ 可能漏合并（需人工看）
"""
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

ROOT = r'D:\azurlane-assetbundle-toolkit'
FILES = ['gallery_src/index.html',
         'scripts/compose_paintings_v2.py',
         'scripts/run_v2_full.py']


def git(*args):
    r = subprocess.run(['git'] + list(args), cwd=ROOT,
                       capture_output=True)
    return r.stdout.decode('utf-8', 'replace'), r.returncode


def lines_of(rev_path):
    out, rc = git('show', rev_path)
    if rc != 0:
        return None
    return out.split('\n')


print('== stash@{0} 是否已并入 HEAD ==')
print()

for f in FILES:
    st = lines_of('stash@{0}:%s' % f)
    hd = lines_of('HEAD:%s' % f)
    if st is None or hd is None:
        print('  %-34s 读取失败' % f)
        continue
    hset = set(hd)
    # stash 里非空行中，HEAD 里找不到的
    missing = [ln for ln in st if ln.strip() and ln not in hset]
    # 反过来：HEAD 有而 stash 没有的（正常，后续提交新增）
    extra = [ln for ln in hd if ln.strip() and ln not in set(st)]
    print('  %-34s' % f)
    print('     stash %5d 行 / HEAD %5d 行' % (len(st), len(hd)))
    print('     stash 独有（HEAD 里没有的非空行）: %d' % len(missing))
    print('     HEAD  独有（后续新增）:           %d' % len(extra))
    if missing:
        print('     ⚠️ stash 独有行样例（需人工确认是否漏合并）:')
        for ln in missing[:8]:
            print('        %s' % ln.strip()[:110])
    print()

print('=' * 70)
print('判定规则：')
print('  · stash 独有 = 0 或仅空白/注释差异 ⇒ 改动已完全并入，可安全 drop')
print('  · stash 独有 有实质代码行        ⇒ 需人工比对，不可 drop')

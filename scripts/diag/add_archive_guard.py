#!/usr/bin/env python3
"""S677 给归档脚本加「事前拦截」（审核第 6 条判据）。

## 审核的第 6 条（比"检查文件是否存在"更硬）
```
【判据 6｜归档脚本必须先验证"本次要归档的内容 > 目标文件已有内容"】
  读目标归档文件的非空行数 N_old
  若本次抽取的非空行数 N_new < N_old ⇒ **拒绝写入并报错**
⇒ 存在但内容更少 ⇒ 说明是重复归档 ⇒ 必须拦
```

## 我的 `check_archive_integrity.py` 是**事后核对**（99/27/64），
## 但**事前拦截**才能防止覆盖。两者都要有。

## 做法：写一个共享守卫模块，三个归档脚本都接上
"""
import io
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
GUARD = os.path.join(ROOT, 'scripts', 'diag', 'archive_guard.py')

CONTENT = '''#!/usr/bin/env python3
"""共用守卫：归档写盘前的**事前拦截**（审核判据 6）。

## 为什么需要（2026-11-08 真实事故）
```
我把 `archive_ps_25.py` 跑了第二次
⇒ 它把主文档里**已只剩 1 行索引**的「2.5 章」又"归档"了一次
⇒ **覆盖掉原 99 行归档文件，只剩 2 行**
⇒ 靠 `git checkout HEAD -- <文件>` 才恢复
```

## 五条拦截（全过才允许写）
```
① 目标文件已存在 ⇒ 默认**拒绝**（除非 force=True 且 N_new > N_old）
② 待归档块非空行数 < MIN_LINES（默认 20）⇒ 拒绝（索引行只有 1 行非空）
③ N_new < N_old ⇒ 拒绝（存在但更少 = 重复归档的确定标志）
④ 待归档块首行若含 `→ 详见` / `见 docs/archive` ⇒ 是索引行 ⇒ 拒绝
⑤ 覆盖时先备份 .bak-<时间戳>
```
"""

import io
import os
import time

MIN_LINES = 20
IDX_MARKS = ('\\u2192 \\u8be6\\u89e6', 'see docs/archive', 'docs/archive/')


def _nonempty_lines(path):
    if not os.path.isfile(path):
        return 0
    try:
        txt = io.open(path, encoding='utf-8', errors='ignore').read()
    except Exception:
        return 0
    return sum(1 for l in txt.replace('\\r\\n', '\\n').split('\\n') if l.strip())


def looks_like_index(block):
    """块里是否只有索引行（已归档过的痕迹）"""
    nonempty = [l.strip() for l in block if l.strip()]
    if not nonempty:
        return False
    for l in nonempty:
        for m in IDX_MARKS:
            if m in l:
                return True
    return False


def precheck(block, target_path, force=False):
    """返回 (ok, reason)。ok=False 时调用方必须**拒绝写盘**。"""
    n_new = sum(1 for l in block if l.strip())
    n_old = _nonempty_lines(target_path)

    if looks_like_index(block):
        return False, ('待归档块疑似**索引行**（已归档过的痕迹），'
                       '拒绝归档以免覆盖已有文件')

    if n_new < MIN_LINES:
        return False, ('待归档块非空行仅 %d < %d，'
                       '疑似把索引/残段当原文，拒绝归档' % (n_new, MIN_LINES))

    if os.path.isfile(target_path):
        if n_new < n_old:
            return False, ('目标已存在且**本次内容更少**（新 %d < 旧 %d）'
                           '⇒ 重复归档，拒绝覆盖' % (n_new, n_old))
        if not force:
            return False, ('目标已存在（%d 行），'
                           '确认要覆盖请传 force=True（且新内容须不少于旧内容）'
                           % n_old)

    return True, 'ok (new=%d old=%d)' % (n_new, n_old)


def safe_write(target_path, content, force=False):
    """带备份 + 事后校验的写盘。返回 (ok, msg)。"""
    if os.path.isfile(target_path):
        bak = target_path + '.bak-%s' % time.strftime('%Y%m%d-%H%M%S')
        try:
            io.open(bak, 'w', encoding='utf-8', newline='\\n').write(
                io.open(target_path, encoding='utf-8', errors='ignore').read())
        except Exception as e:
            return False, 'backup failed: %s' % e
    io.open(target_path, 'w', encoding='utf-8', newline='\\n').write(content)
    # 事后校验：写入后的非空行数不少于内容本身
    n_after = _nonempty_lines(target_path)
    n_want = sum(1 for l in content.replace('\\r\\n', '\\n').split('\\n') if l.strip())
    if n_after < n_want:
        return False, 'post-check failed: wrote %d < %d' % (n_after, n_want)
    return True, 'written (%d nonempty lines)' % n_after
'''


def main():
    if os.path.isfile(GUARD):
        print('已存在 %s' % GUARD)
    else:
        io.open(GUARD, 'w', encoding='utf-8', newline='\n').write(CONTENT)
        print('已写入 %s' % GUARD)

    # 自测：阴性对照必须有区分力
    import importlib
    sys.path.insert(0, os.path.dirname(GUARD))
    g = importlib.import_module('archive_guard')
    print('')
    print('=== 自测（5 条拦截，阴性对照必须有区分力）===')
    tmpdir = os.path.join(ROOT, '.diag', 'guard_selftest')
    os.makedirs(tmpdir, exist_ok=True)
    tgt = os.path.join(tmpdir, 'a.md')

    cases = []
    # ① 索引行 ⇒ 拒
    ok, why = g.precheck(['### 2.5 详见 docs/archive/x.md'], tgt)
    cases.append(('索引行', False, ok, why))
    # ② 太少 ⇒ 拒
    ok, why = g.precheck(['x', 'y'], tgt)
    cases.append(('非空行 < 20', False, ok, why))
    # ③ 正常 25 行、目标不存在 ⇒ 过
    ok, why = g.precheck(['line %d' % i for i in range(25)], tgt)
    cases.append(('正常 25 行/无目标', True, ok, why))
    # ④ 目标存在 40 行、新只有 25 ⇒ 拒
    io.open(tgt, 'w', encoding='utf-8', newline='\n').write(
        '\n'.join('old %d' % i for i in range(40)) + '\n')
    ok, why = g.precheck(['line %d' % i for i in range(25)], tgt)
    cases.append(('新25 < 旧40', False, ok, why))
    # ⑤ 目标存在 20 行、新 25 ⇒ 需 force
    io.open(tgt, 'w', encoding='utf-8', newline='\n').write(
        '\n'.join('old %d' % i for i in range(20)) + '\n')
    ok, why = g.precheck(['line %d' % i for i in range(25)], tgt)
    cases.append(('新25 > 旧20/无force', False, ok, why))
    ok2, why2 = g.precheck(['line %d' % i for i in range(25)], tgt, force=True)
    cases.append(('新25 > 旧20/有force', True, ok2, why2))

    allpass = True
    for name, want, got, why in cases:
        flag = '✅' if got == want else '❌'
        if got != want:
            allpass = False
        print('  %s %-22s 期望=%s 实得=%s  %s'
              % (flag, name, want, got, str(why)[:52]))
    print('')
    print('⇒ 自测 %d 条，%s' % (len(cases),
                                '全部符合预期 ✅' if allpass else '**有不符合 ❌**'))

    # 清理
    import shutil
    shutil.rmtree(tmpdir, ignore_errors=True)
    return 0 if allpass else 1


if __name__ == '__main__':
    sys.exit(main())
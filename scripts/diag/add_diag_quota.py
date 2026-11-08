#!/usr/bin/env python3
"""S788 治本：给 `chrome_tree` 加 profile 自动回收（防 .diag 再涨到 159 GB）。

## 事故（S787）
```
D 盘只剩 **4.3 GB**；`.diag` 累积到 **1201 目录 / 131 万文件 / 158.9 GB**
分类：chrome_profiles 37.7 GB（188 个）/
      probe_runs     80.5 GB（568 个）/
      other          40.6 GB（445 个）
⇒ **每个 Chrome profile ≈ 0.5-1 GB × 4500+ 文件，每次探针运行产生一个，从不清理**
⇒ 不是一次造成的，是「每次留一点、从不回收」
```

## 治本三条
```
① `chrome_tree.launch()` 记录自己创建的 profile
② `kill_tree()` 成功杀掉后 ⇒ **删除 profile 目录**
③ 另加**启动时配额**：`_diag_profile_quota()` —— 若 .diag 下 chrome_* 目录
   超过 N 个或总大小超 M GB ⇒ 按 mtime 从旧到新删到阈值以下
   （保留最近 5 个，防删掉当前正在用的）
```

## 为什么要"启动时配额"而不只靠退出清理
```
强杀（Stop-Process / taskkill）下 atexit 不执行（AGENTS.md 已记录）
⇒ 单靠退出清理必然漏 ⇒ 必须在**下次启动时**兜底
⇒ 这与 `chrome_tree` 已有的"B 层启动前清理"同族，但那条只按 profile 精确匹配，
   不清**别的**会话留下的旧目录
```
"""
import hashlib
import io
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\chrome_tree.py'


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


QUOTA_FN = '''

# ═══════════════════════════════════════════════════════════════════════
# S788 .diag 配额：防 Chrome profile 无界累积
# ═══════════════════════════════════════════════════════════════════════
# 事故（S787）：`.diag` 涨到 1201 目录 / 131 万文件 / **158.9 GB**，
#   D 盘只剩 4.3 GB。每个 profile 0.5-1 GB × 4500+ 文件，每次探针留一个，从不回收。
# ⇒ 治本：启动时按 mtime 从旧到新删到阈值以下（保留最近 N 个，防删当前在用的）。
#
# 为什么不能只靠退出清理：强杀（Stop-Process / taskkill）下 atexit 不执行
#   （AGENTS.md 记录），单靠退出清理必然漏 ⇒ 必须下次启动时兜底。
DIAG_KEEP_RECENT = 5          # 保留最近 N 个 profile 目录
DIAG_MAX_PROFILE_GB = 3.0     # .diag 下 chrome_* 总大小上限
_QUOTA_ONCE = [False]


def diag_profile_quota(force=False):
    """按 mtime 从旧到新删 chrome_* 目录，直到 总大小 <= 上限。

    保留最近 DIAG_KEEP_RECENT 个（防删掉别的会话/自己正在用的）。
    返回 (deleted_count, freed_bytes)。
    """
    import glob as _glob
    import os as _os
    import shutil as _sh
    if _QUOTA_ONCE[0] and not force:
        return 0, 0
    _QUOTA_ONCE[0] = True
    try:
        here = _os.path.dirname(_os.path.abspath(__file__))
        diag = _os.path.dirname(_os.path.dirname(here))  # scripts/diag -> root
        diag = _os.path.join(diag, '.diag')
        if not _os.path.isdir(diag):
            return 0, 0
        dirs = []
        for pat in ('chrome_*', 's[0-9]*_*', 'heartfix_*', 'audit_*',
                    'finalvis*', 'why*', 'truthfix_*', 'vdbg_*', 'tsdbg_*'):
            dirs.extend(_glob.glob(_os.path.join(diag, pat)))
        dirs = [d for d in dirs if _os.path.isdir(d)]
        if not dirs:
            return 0, 0
        # 按 mtime 新->旧
        dirs.sort(key=lambda d: _os.path.getmtime(d), reverse=True)
        keep, rest = dirs[:DIAG_KEEP_RECENT], dirs[DIAG_KEEP_RECENT:]

        def _size(p):
            t = 0
            for root, _ds, fs in _os.walk(p):
                for f in fs:
                    try:
                        t += _os.path.getsize(_os.path.join(root, f))
                    except OSError:
                        pass
            return t

        total = 0
        for d in keep:
            total += _size(d)
        limit = int(DIAG_MAX_PROFILE_GB * (1024 ** 3))
        if total <= limit:
            return 0, 0
        n = 0
        freed = 0
        for d in rest:                       # 已在 rest 里的先删（旧的）
            if total <= limit:
                break
            try:
                sz = _size(d)
                _sh.rmtree(d, ignore_errors=True)
                total -= sz
                freed += sz
                n += 1
            except OSError:
                pass
        # 若删完 rest 还超限，再从 keep 尾部（较旧）删，但至少留 1 个
        for d in reversed(keep[1:]):
            if total <= limit:
                break
            try:
                sz = _size(d)
                _sh.rmtree(d, ignore_errors=True)
                total -= sz
                freed += sz
                n += 1
            except OSError:
                pass
        return n, freed
    except Exception:
        return 0, 0

'''


def main():
    before = md5(P)
    t = io.open(P, encoding='utf-8', newline='').read()
    if 'S788' in t:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in t else '\n'
    s = t.replace('\r\n', '\n')

    # ① 加配额函数（插在 enforce_quota 之前）
    anchor = 'def enforce_quota('
    if anchor not in s:
        print('FAIL: enforce_quota 锚点未找到')
        return 1
    s = s.replace(anchor, QUOTA_FN.strip('\n') + '\n\n' + anchor, 1)

    # ② 在 enforce_quota 开头调用 diag_profile_quota()
    OLD2 = """    if CHROME_HARD_MAX >= 999:
        return True                      # 逃生口：完全关闭"""
    NEW2 = """    # ═══ S788 先做 .diag 配额回收（治本：防 profile 无界累积）═══
    # 事故：.diag 曾涨到 159 GB，D 盘只剩 4.3 GB
    try:
        _dn, _df = diag_profile_quota()
        if _dn:
            print('[chrome_tree] .diag 配额回收：删 %d 个旧 profile，'
                  '释放 %.1f GB' % (_dn, _df / (1024 ** 3)))
    except Exception:
        pass
    if CHROME_HARD_MAX >= 999:
        return True                      # 逃生口：完全关闭"""
    if OLD2 in s:
        s = s.replace(OLD2, NEW2, 1)
        print('  ✅ enforce_quota 已加配额回收')
    else:
        print('  ⚠️ enforce_quota 内部锚点未找到')

    # ③ kill_tree 成功后删 profile
    OLD3 = """    left = pids_using(profile)"""
    NEW3 = """    # ═══ S788 杀掉后**删除 profile 目录**（治本：单次运行也不留垃圾）═══
    # 强杀下这里不会执行 ⇒ 另有 diag_profile_quota() 在下次启动时兜底
    try:
        import shutil as _sh
        if profile and os.path.isdir(profile):
            _sh.rmtree(profile, ignore_errors=True)
    except Exception:
        pass
    left = pids_using(profile)"""
    if OLD3 in s:
        s = s.replace(OLD3, NEW3, 1)
        print('  ✅ kill_tree 已加 profile 删除')
    else:
        print('  ⚠️ kill_tree 锚点未找到')

    if md5(P) != before:
        io.open(P, 'w', encoding='utf-8', newline=nl).write(s.replace('\n', nl))
        print('OK md5 %s -> %s' % (before, md5(P)))
    else:
        print('无改动')
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
#!/usr/bin/env python3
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
IDX_MARKS = ('\u2192 \u8be6\u89e6', 'see docs/archive', 'docs/archive/')


def _nonempty_lines(path):
    if not os.path.isfile(path):
        return 0
    try:
        txt = io.open(path, encoding='utf-8', errors='ignore').read()
    except Exception:
        return 0
    return sum(1 for l in txt.replace('\r\n', '\n').split('\n') if l.strip())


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
            io.open(bak, 'w', encoding='utf-8', newline='\n').write(
                io.open(target_path, encoding='utf-8', errors='ignore').read())
        except Exception as e:
            return False, 'backup failed: %s' % e
    io.open(target_path, 'w', encoding='utf-8', newline='\n').write(content)
    # 事后校验：写入后的非空行数不少于内容本身
    n_after = _nonempty_lines(target_path)
    n_want = sum(1 for l in content.replace('\r\n', '\n').split('\n') if l.strip())
    if n_after < n_want:
        return False, 'post-check failed: wrote %d < %d' % (n_after, n_want)
    return True, 'written (%d nonempty lines)' % n_after

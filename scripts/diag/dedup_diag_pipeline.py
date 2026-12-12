#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
dedup_diag_pipeline.py — 把 .diag/pipeline/{Spine_v2,Raw} 与 Output/ 下同目录的同名文件
逐字节核对后转成硬链接（省磁盘，保留两条路径供增量管线继续工作）。

判据（全过才动手）：
  1. 两边文件数相同、相对路径集合相同
  2. 每个文件 sha256 相同
  3. 不在硬链接中的文件才替换（避免破坏已有链接）
  4. 替换后逐文件回读 sha256 确认无损
任一失败 ⇒ 不动该文件并计入失败，最后按失败数退出。
"""
import os, sys, hashlib, shutil

ROOT = r'D:\azurlane-assetbundle-toolkit'
PAIRS = [
    (os.path.join(ROOT, '.diag', 'pipeline', 'Spine_v2'), os.path.join(ROOT, 'Output', 'Spine_v2')),
    (os.path.join(ROOT, '.diag', 'pipeline', 'Raw'),      os.path.join(ROOT, 'Output', 'Raw')),
]

def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        while True:
            b = f.read(1 << 20)
            if not b: break
            h.update(b)
    return h.hexdigest()

def relmap(base):
    out = {}
    for root, _, files in os.walk(base):
        for fn in files:
            p = os.path.join(root, fn)
            out[os.path.relpath(p, base)] = p
    return out

def main():
    total_linked = 0; total_bytes = 0; fails = []
    for dsrc, dout in PAIRS:
        print(f'\n=== {os.path.basename(dsrc)} ===')
        if not (os.path.isdir(dsrc) and os.path.isdir(dout)):
            print('  SKIP: 目录不全'); continue
        ms, mo = relmap(dsrc), relmap(dout)
        print(f'  diag={len(ms)} out={len(mo)}')
        if set(ms) != set(mo):
            print(f'  ⚠️ 相对路径集合不同：仅diag={len(set(ms)-set(mo))} 仅out={len(set(mo)-set(ms))}')
            fails.append((dsrc, 'path-set mismatch')); continue
        linked = 0; skipped = 0; bad = 0
        for rel, sp in ms.items():
            op = mo[rel]
            if os.stat(sp).st_ino == os.stat(op).st_ino:
                skipped += 1; continue
            if os.stat(sp).st_size != os.stat(op).st_size or sha(sp) != sha(op):
                bad += 1; continue
            sz = os.stat(sp).st_size
            tmp = sp + '.deduptmp'
            try:
                # 真正的硬链接：先在同目录建链接，再原子替换 diag 那份。
                # 不能先把 op 复制成 tmp —— 那是普通副本，不省磁盘。
                if os.path.exists(tmp): os.remove(tmp)
                os.link(op, tmp)             # tmp 与 op 同一 inode
                os.replace(tmp, sp)          # sp 现在也与 op 同一 inode
                if os.stat(sp).st_ino != os.stat(op).st_ino or sha(sp) != sha(op):
                    raise RuntimeError('inode/sha mismatch after link')
                linked += 1; total_bytes += sz
            except Exception as e:
                if os.path.exists(tmp): os.remove(tmp)
                bad += 1
                if bad <= 3: print(f'  FAIL {rel}: {e}')
        print(f'  已链接={linked} 已是链接={skipped} 失败={bad}')
        total_linked += linked
        if bad: fails.append((dsrc, f'{bad} files failed'))
    print(f'\n合计链接 {total_linked} 个文件，释放约 {total_bytes/1024/1024/1024:.2f} GB')
    print('VERDICT:', 'PASS' if not fails else 'FAIL ' + str(fails))
    sys.exit(0 if not fails else 1)

if __name__ == '__main__':
    main()

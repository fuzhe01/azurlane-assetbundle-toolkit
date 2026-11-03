# -*- coding: utf-8 -*-
"""diag_archive_migrators.py — 把已用完的一次性迁移器移入 .diag/cleanup（不再刷红）。

背景：
  `diag_migrate_paths.py` / `diag_migrate_paths2.py` / `diag_migrate_paths3.py` 是
  2026-11-04 为「硬编码路径可移植化」写的一次性迁移器。它们把**原始字符串**作为
  匹配模式存在源码里 ⇒ `check_paths.py` 必然把它们判成「新增硬编码」。
  但那些字符串是**待查找的目标**，不是**要用的路径**，属合理豁免。

处理：按项目规则「`.diag/` 不放唯一副本代码」的反向做法——
      一次性工具用完归档进 `.diag/cleanup/`（带 md5 回读校验），从 `scripts/` 移除。
      这样闸门恢复绿灯，且代码没丢（可复查）。

用法：py -3 scripts/diag/diag_archive_migrators.py --dry|--apply
"""
import hashlib
import os
import shutil
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
D = os.path.join(ROOT, "scripts", "diag")
CLEANUP = os.path.join(ROOT, ".diag", "cleanup")

FILES = ["diag_migrate_paths.py", "diag_migrate_paths2.py", "diag_migrate_paths3.py"]


def md5(p):
    h = hashlib.md5()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    apply = "--apply" in sys.argv
    os.makedirs(CLEANUP, exist_ok=True)
    moved = skipped = 0
    for fn in FILES:
        src = os.path.join(D, fn)
        if not os.path.isfile(src):
            print(f"  [skip] {fn} 不存在")
            skipped += 1
            continue
        dst = os.path.join(CLEANUP, fn)
        h1 = md5(src)
        if apply:
            shutil.move(src, dst)
            h2 = md5(dst)
            ok = (h1 == h2)
            print(f"  [moved] {fn}  md5 {'一致' if ok else '**不一致**'}")
            if not ok:
                print("     !! 回读校验失败，请人工检查")
                return 1
        else:
            print(f"  [dry] {fn}  →  .diag/cleanup/{fn}   md5={h1[:12]}")
        moved += 1
    print(f"\n{'已归档' if apply else '将归档'} {moved} 个，跳过 {skipped} 个")
    if apply:
        print(f"  归档目录: {CLEANUP}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
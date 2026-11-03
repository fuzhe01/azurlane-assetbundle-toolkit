# -*- coding: utf-8 -*-
"""diag_verify_paths_migration.py — 校验 path 迁移后全部脚本可解析、核心出口可用。"""
import ast
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
S = os.path.join(ROOT, "scripts")

CHANGED = [
    "diag/check_dup_curves.py",
    "diag/probe_looptime2.py",
    "diag/l2d_segtype_audit.py",
    "diag/l2d_motion_fidelity_audit.py",
    "diag/l2d_segtype_confusion.py",
    "diag/ensure_servers.py",
    "diag/l2d_const_audit_batch.py",
    "diag/vis_auto_l2d.py",
    "diag/serve_live2d.py",
    "diag/ensure_server_l2d.py",
    "diag/diag_append_s131_as_205.py",
    "diag/diag_migrate_missing_commits.py",
    "diag/diag_verify_migration.py",
    "paths.py",
]


def main():
    print("=" * 80)
    print("① 改动文件语法解析")
    print("=" * 80)
    bad = 0
    for rel in CHANGED:
        p = os.path.join(S, rel)
        if not os.path.isfile(p):
            print(f"  [缺] {rel}")
            bad += 1
            continue
        try:
            with open(p, encoding="utf-8") as f:
                ast.parse(f.read())
            print(f"  OK   {rel}")
        except SyntaxError as e:
            print(f"  FAIL {rel}: L{e.lineno} {e.msg}")
            bad += 1

    print("\n" + "=" * 80)
    print("② paths.py 出口")
    print("=" * 80)
    sys.path.insert(0, S)
    import paths as P
    for name in ("ROOT", "OUT", "GALLERY_OUT", "ARCHIVE", "ARCHIVE_OUT"):
        print(f"  {name:<12} = {getattr(P, name, 'MISSING')}")
    live2d = (os.path.join(P.ARCHIVE_OUT, "Live2D") if P.ARCHIVE_OUT else None)
    print(f"  ARCHIVE Live2D 存在 = {os.path.isdir(live2d) if live2d else 'ARCHIVE 不可用'}")

    print("\n" + "=" * 80)
    print(f"判定：{'✅ 全部通过' if bad == 0 else f'❌ {bad} 个失败'}")
    print("=" * 80)
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
# -*- coding: utf-8 -*-
"""diag_verify_migration.py — 核对 5 个旧提交的实际迁移状态（只读）。

审计过程（2026-11-04）：
  · `b965b14` DORM3D 归档     → 本仓库已有（`295eff5` 11-02 就搬了）       ✅ 无需搬
  · `eb462bf` §131 HitAreas   → 本仓库无（编号撞车）→ 已并入为 **§205**    ✅ 已搬
  · `d63a33b` extract_hitareas/fix_model3 → 本仓库已有（`c38e6c7`/`a03d228`）✅ 无需搬
  · `a79d178` 拖拽区去重      → 本仓库已有（`55c33ac` 独立做出等价修复）    ✅ 无需搬
  · `ada2c82` mask 8192→2048  → 本仓库**没有** → 已改                       ✅ 已搬

本脚本逐项给出可验证的判据（不是凭印象），并列出「旧仓库有、本仓库深度不同」的文件。
"""
import hashlib
import json
import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import paths as P  # noqa: E402  可移植化（§206）
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OLD = P.ARCHIVE
CUR = ROOT


def git(cwd, *args):
    r = subprocess.run(["git"] + list(args), cwd=cwd, capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    return r.stdout if r.returncode == 0 else ""


def read(p):
    try:
        with open(os.path.join(CUR, p), encoding="utf-8") as f:
            return f.read()
    except Exception:
        return ""


def main():
    print("=" * 96)
    print("5 个旧提交的迁移状态核对")
    print("=" * 96)

    results = []

    # 1) b965b14 DORM3D
    p = "docs/DORM3D_INVESTIGATION_20261101.md"
    cur = read(p)
    old = git(OLD, "show", "b965b14:" + p)
    same_hash = (hashlib.md5(cur.encode()).hexdigest() ==
                 hashlib.md5(old.encode()).hexdigest()) if cur and old else False
    results.append(("b965b14 DORM3D 归档", p,
                    f"本仓库 {len(cur.splitlines())} 行 / 旧 {len(old.splitlines())} 行",
                    "✅ 内容 md5 一致" if same_hash else "⚠️ 内容不同",
                    "无需搬"))

    # 2) eb462bf §131 → §205
    ts = read("docs/TROUBLESHOOTING.md")
    has205 = "## §205." in ts
    has_ray = "CubismRaycastable" in ts
    results.append(("eb462bf §131 HitAreas", "docs/TROUBLESHOOTING.md",
                    f"§205 存在={has205}  含 CubismRaycastable={has_ray}",
                    "✅ 已并入为 §205" if (has205 and has_ray) else "❌ 未并入",
                    "已搬"))

    # 3) d63a33b extract_hitareas / fix_model3
    eh = read("scripts/extract_hitareas.py")
    fm = read("scripts/fix_model3.py")
    eh_ok = "CubismRaycastable" in eh
    fm_ok = "CubismRaycastable" in fm and "_load_hitarea_truth" in fm
    results.append(("d63a33b 判定区权威清单", "scripts/extract_hitareas.py / fix_model3.py",
                    f"extract 含真源逻辑={eh_ok}  fix_model3 读权威清单={fm_ok}",
                    "✅ 本仓库已有（更严格：缺真源即硬失败）" if (eh_ok and fm_ok) else "❌ 缺",
                    "无需搬"))

    # 4) a79d178 拖拽区去重
    idx = read("gallery_src/index.html")
    has_knownidx = "_knownIdx" in idx
    results.append(("a79d178 拖拽区去重", "gallery_src/index.html",
                    f"_knownIdx 存在={has_knownidx}",
                    "✅ 本仓库已有（55c33ac 独立做出等价修复）" if has_knownidx else "❌ 缺",
                    "无需搬"))

    # 5) ada2c82 mask buffer
    m = re.search(r"_n<(\d+)\)\s*_n\*=2", idx)
    m2 = re.search(r"while\(_n<_need && _n<(\d+)\)", idx)
    val = m2.group(1) if m2 else (m.group(1) if m else "?")
    has_note = "2026-11-04 从旧存档并入" in idx
    results.append(("ada2c82 mask 8192→2048", "gallery_src/index.html",
                    f"当前上限={val}  并入注释={has_note}",
                    "✅ 已改为 2048" if val == "2048" else f"❌ 仍为 {val}",
                    "已搬"))

    print(f"\n{'提交':<26}{'状态':<38}{'判据':<44}{'结论':<10}")
    print("-" * 120)
    for name, path, crit, status, verdict in results:
        print(f"{name:<26}{status:<38}{crit[:42]:<44}{verdict:<10}")

    # ===== 额外：全库比对「旧仓库有而本仓库深度不同」的文件 =====
    print("\n" + "=" * 96)
    print("补充：旧仓库 HEAD 与本仓库在**同名文件**上的行数差异（只列 >5% 的）")
    print("=" * 96)
    old_files = git(OLD, "ls-tree", "-r", "--name-only", "HEAD").splitlines()
    diffs = []
    for p in old_files:
        if not p.endswith((".py", ".md", ".html", ".json", ".bat")):
            continue
        cp = os.path.join(CUR, p)
        if not os.path.isfile(cp):
            continue
        o = git(OLD, "show", "HEAD:" + p)
        try:
            with open(cp, encoding="utf-8") as f:
                c = f.read()
        except Exception:
            continue
        lo, lc = len(o.splitlines()), len(c.splitlines())
        if lo == 0 or lc == 0:
            continue
        delta = abs(lo - lc) / max(lo, lc)
        if delta > 0.05:
            diffs.append((delta, p, lo, lc))
    diffs.sort(reverse=True)
    print(f"  共 {len(diffs)} 个文件（行数差异 >5%）\n")
    print(f"  {'文件':<56}{'旧':>7}{'本':>7}{'差':>8}")
    print("  " + "-" * 78)
    for d, p, lo, lc in diffs[:22]:
        print(f"  {p[:54]:<56}{lo:>7}{lc:>7}{d*100:>7.1f}%")
    if len(diffs) > 22:
        print(f"  … 另有 {len(diffs)-22} 个")

    return 0


if __name__ == "__main__":
    sys.exit(main())
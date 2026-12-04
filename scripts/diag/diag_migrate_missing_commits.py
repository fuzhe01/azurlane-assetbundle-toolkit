# -*- coding: utf-8 -*-
"""diag_migrate_missing_commits.py — 审计旧仓库 5 个缺失提交的改动面（只读）。

背景（2026-11-04 事故）：
  本仓库 2026-11-01 22:49 合并了 fuzhe01 的 97 个提交（886eb54），
  但旧仓库 `D:\\Azur Lane Assets` 合并点**之后**还有 5 个提交从未搬过来：
    ada2c82  mask buffer 8192→2048
    d63a33b  判定区改读源包权威清单
    a79d178  拖拽区去重按 drawable 索引
    eb462bf  §131 HitAreas 真源是 CubismRaycastable
    b965b14  3D 宿舍调研归档

本脚本（只读）逐提交列出：
  ① 改了哪些文件、增删行数
  ② 哪些文件**本仓库已存在**（可三方比对）
  ③ 哪些是本仓库没有的新文件
  ④ 高危冲突预判：该提交涉及的文件在本仓库是否已被我今天的提交改过

输出供人工确认迁移策略，不自动执行。
"""
import json
import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import paths as P  # noqa: E402  可移植化（§206）
import subprocess

sys.stdout.reconfigure(encoding="utf-8")
OLD = P.ARCHIVE
CUR = P.ROOT

COMMITS = [
    ("ada2c82", "Live2D mask buffer 上限 8192->2048"),
    ("d63a33b", "Live2D 判定区改读源包权威清单"),
    ("a79d178", "拖拽区去重改按 drawable 索引"),
    ("eb462bf", "TROUBLESHOOTING §131 HitAreas 真源"),
    ("b965b14", "3D 宿舍调研归档"),
]


def git(cwd, *args, check=False):
    r = subprocess.run(["git"] + list(args), cwd=cwd,
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace")
    if check and r.returncode != 0:
        return None
    return r.stdout


def files_of(cwd, commit):
    """该提交改动的文件列表（含状态 A/M/D + 增删行）。"""
    out = git(cwd, "show", "--numstat", "--format=", commit)
    res = []
    for ln in (out or "").splitlines():
        parts = ln.split("\t")
        if len(parts) != 3:
            continue
        add, dele, path = parts
        res.append({"add": add, "del": dele, "path": path})
    return res


def status_of(cwd, commit):
    out = git(cwd, "show", "--name-status", "--format=", commit)
    res = {}
    for ln in (out or "").splitlines():
        parts = ln.split("\t")
        if len(parts) >= 2:
            res[parts[1]] = parts[0]
    return res


def exists_in_cur(rel):
    return os.path.exists(os.path.join(CUR, rel))


def touched_by_today(rel):
    """本仓库 11-03 之后是否改过该文件（我今天的提交）。"""
    out = git(CUR, "log", "--format=%h", "--since=2026-11-03 00:00", "--", rel)
    return bool((out or "").strip())


def main():
    print("=" * 96)
    print("旧仓库 5 个缺失提交的改动面审计")
    print("=" * 96)

    summary = []
    for h, title in COMMITS:
        st = status_of(OLD, h)
        fl = files_of(OLD, h)
        total_add = sum(int(x["add"]) for x in fl if x["add"].isdigit())
        total_del = sum(int(x["del"]) for x in fl if x["del"].isdigit())
        print(f"\n【{h}】{title}")
        print(f"  文件 {len(fl)} 个   +{total_add} / -{total_del}")
        print(f"  {'状态':<4}{'文件':<52}{'+':>6}{'-':>6}{'本仓库':>10}{'冲突':>8}")
        print("  " + "-" * 92)
        for x in fl:
            p = x["path"]
            s = st.get(p, "?")
            ex = "有" if exists_in_cur(p) else "**无**"
            cf = "⚠️今日改过" if touched_by_today(p) else ""
            print(f"  {s:<4}{p[:50]:<52}{x['add']:>6}{x['del']:>6}{ex:>10}{cf:>8}")
        summary.append((h, title, len(fl), total_add, total_del, fl))

    # 汇总：跨提交的文件全集
    print("\n" + "=" * 96)
    print("汇总：全部涉及的文件（去重）")
    print("=" * 96)
    allfiles = {}
    for h, title, _n, _a, _d, fl in summary:
        for x in fl:
            p = x["path"]
            allfiles.setdefault(p, []).append(h)
    print(f"  共 {len(allfiles)} 个不同文件\n")
    for p in sorted(allfiles):
        ex = "✅" if exists_in_cur(p) else "❌缺"
        cf = " ⚠️今日改过" if touched_by_today(p) else ""
        print(f"  {ex} {p[:70]:<72} {','.join(allfiles[p])}{cf}")

    # 分三类
    print("\n" + "=" * 96)
    print("分类")
    print("=" * 96)
    can = [p for p in allfiles if exists_in_cur(p)]
    cannot = [p for p in allfiles if not exists_in_cur(p)]
    conflict = [p for p in allfiles if exists_in_cur(p) and touched_by_today(p)]
    print(f"  A 本仓库已存在（需三方比对）: {len(can)}")
    for p in can:
        mark = " ⚠️" if p in conflict else ""
        print(f"     {p}{mark}")
    print(f"\n  B 本仓库没有（可直接新增）: {len(cannot)}")
    for p in cannot:
        print(f"     {p}")
    print(f"\n  C **冲突高危**（本仓库今天改过）: {len(conflict)}")
    for p in conflict:
        print(f"     {p}   ← 需人工决定合并策略")

    return 0


if __name__ == "__main__":
    sys.exit(main())
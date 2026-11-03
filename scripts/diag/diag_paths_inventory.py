# -*- coding: utf-8 -*-
"""diag_paths_inventory.py — 盘点所有硬编码绝对路径的**实际形态**（只读）。

目的：不能盲目批量替换。先按「路径指向哪」分类：
  A 指向旧副本 Azur Lane Assets       → 危险（会读旧产物）
  B 指向本仓库 azurlane-assetbundle   → 可机械替换为 P.ROOT
  C 指向其他绝对位置（Users、Program Files）→ 视用途
  D 只是注释/文档字符串里的举例          → 不影响运行，可留

输出每类计数 + 文件名清单 + 一行样例，供决定迁移策略。
"""
import json
import os
import re
import sys
from collections import defaultdict

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
S = os.path.join(ROOT, "scripts")

# 与 check_paths.py 同款正则，但更宽（要抓出所有形态）
PAT = re.compile(r'[A-Za-z]:[\\/](?:Users|Program Files|Program Files \(x86\)|'
                 r'Azur Lane Assets|azurlane|Python|Windows|GOG|Steam|ProgramData)')


def classify(line, path):
    s = line
    if "azurlane-assetbundle-toolkit" in s or "azurlane-assetbundle" in s:
        return "B 本仓库"
    if "Azur Lane Assets" in s:
        return "A 旧副本"
    if re.search(r'[A-Za-z]:[\\/]Users', s):
        return "C 用户目录"
    if re.search(r'[A-Za-z]:[\\/](Program Files|Python|Windows|ProgramData)', s):
        return "C 系统目录"
    return "D 其它"


def is_comment_or_doc(line, content_lines, lineno):
    st = line.strip()
    if st.startswith("#") or st.startswith('"""') or st.startswith("'''"):
        return True
    # 简单判断：该行在 docstring 内
    in_doc = False
    cnt = 0
    for i, ln in enumerate(content_lines[:lineno - 1], 1):
        n = ln.count('"""') + ln.count("'''")
        cnt += n
    return cnt % 2 == 1


def main():
    buckets = defaultdict(list)
    files = []
    for dirpath, _dirs, names in os.walk(S):
        for fn in names:
            if not fn.endswith((".py", ".bat", ".ps1")):
                continue
            p = os.path.join(dirpath, fn)
            rel = os.path.relpath(p, ROOT).replace("\\", "/")
            if rel.endswith("paths.py"):
                continue
            try:
                with open(p, encoding="utf-8", errors="replace") as f:
                    lines = f.read().splitlines()
            except Exception:
                continue
            hits = []
            for i, ln in enumerate(lines, 1):
                if not PAT.search(ln):
                    continue
                cat = classify(ln, rel)
                comment = is_comment_or_doc(ln, lines, i)
                hits.append({"line": i, "cat": cat, "comment": comment,
                             "text": ln.strip()[:110]})
            if hits:
                files.append((rel, hits))
                for h in hits:
                    buckets[(h["cat"], h["comment"])].append((rel, h))

    print("=" * 96)
    print("硬编码绝对路径盘点")
    print("=" * 96)
    total = sum(len(h) for _r, h in files)
    print(f"  涉及文件 {len(files)} 个，命中 {total} 处\n")

    print(f"  {'分类':<14}{'在注释/文档里':>14}{'出现次数':>10}{'涉及文件':>10}")
    print("  " + "-" * 56)
    for (cat, cm), arr in sorted(buckets.items()):
        nfiles = len({a[0] for a in arr})
        print(f"  {cat:<14}{('是' if cm else '否'):>14}{len(arr):>10}{nfiles:>10}")

    # 分别列出 A（危险）与 B（可机械替换）
    for want, label in (("A 旧副本", "🔴 A 类：指向旧副本（必须修）"),
                        ("B 本仓库", "🟡 B 类：指向本仓库（可替换为 P.ROOT）")):
        arr = [a for (cat, cm), v in buckets.items() if cat == want for a in v]
        print("\n" + "=" * 96)
        print(f"{label}：{len(arr)} 处 / {len({a[0] for a in arr})} 文件")
        print("=" * 96)
        byfile = defaultdict(list)
        for rel, h in arr:
            byfile[rel].append(h)
        for rel in sorted(byfile):
            print(f"\n  {rel}  ({len(byfile[rel])} 处)")
            for h in byfile[rel][:3]:
                print(f"      L{h['line']}: {h['text']}")

    # 保存清单供批量处理
    out = os.path.join(ROOT, ".diag", "paths_inventory.json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    data = {rel: hits for rel, hits in files}
    with open(out, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    print(f"\n  清单已存: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
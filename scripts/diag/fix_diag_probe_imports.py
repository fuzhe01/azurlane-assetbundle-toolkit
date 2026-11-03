# -*- coding: utf-8 -*-
"""fix_probe_paths_import3.py — 最终版：把 sys.path 设置提到所有本地 import 之前。

前两版失败原因链：
  v1: 只移动 `import paths`，但 `import chrome_tree` 也在 sys.path 之前 ⇒ 同样 ModuleNotFoundError
  v2: 修好了 paths，但仍没管 chrome_tree

正确结构必须是：
    import 标准库
    _HERE = ...
    for _p in (...): sys.path.insert(...)
    import websocket, chrome_tree, paths    ← 全部本地模块都在 sys.path 之后
"""
import os
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__))
FILES = ["l2d_look3_probe.py", "l2d_meta_load_probe.py", "l2d_physics_probe.py",
         "l2d_runtime_features_probe.py", "l2d_dual_mode_probe.py"]

# 需要在 sys.path 之后导入的本地/第三方模块
LOCAL_IMPORTS = ["import websocket  # noqa: E402",
                 "import chrome_tree  # noqa: E402",
                 "import paths as _paths  # noqa: E402"]

PAT_ANY_LOCAL = re.compile(
    r"^\s*(import\s+websocket|import\s+chrome_tree|import\s+paths\s+as\s+_paths)\b")
PAT_HERE = re.compile(r"^\s*_HERE\s*=\s*os\.path\.dirname")
PAT_STDPATH = re.compile(r"^\s*if\s+_p\s+not\s+in\s+sys\.path")
PAT_INSERT = re.compile(r"^\s*sys\.path\.insert\(0,\s*_p\)")


def fix(path):
    with open(path, encoding="utf-8") as f:
        lines = f.read().split("\n")

    # 1) 找出并删除：所有本地 import、所有旧的 sys.path 块
    kept = []
    for l in lines:
        if PAT_ANY_LOCAL.match(l):
            continue
        if PAT_HERE.match(l):
            continue
        if PAT_STDPATH.match(l):
            continue
        if PAT_INSERT.match(l):
            continue
        if re.match(r"^\s*for\s+_p\s+in\s+\(_HERE", l):
            continue
        if re.match(r"^\s*_p\s*=\s*os\.path\.abspath\(_p\)", l):
            continue
        kept.append(l)
    lines = kept

    # 2) 找插入点：最后一个顶层 `import xxx` 行之后
    idx = None
    for i, l in enumerate(lines):
        if re.match(r"^import\s+\w+", l) or re.match(r"^from\s+\w+\s+import", l):
            idx = i
    if idx is None:
        return "no-import-anchor"

    block = [
        "",
        "_HERE = os.path.dirname(os.path.abspath(__file__))",
        "for _p in (_HERE, os.path.join(_HERE, '..')):",
        "    _p = os.path.abspath(_p)",
        "    if _p not in sys.path:",
        "        sys.path.insert(0, _p)",
    ] + LOCAL_IMPORTS

    for k, bl in enumerate(block):
        lines.insert(idx + 1 + k, bl)

    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines))
    return "fixed"


def verify(path):
    code = (
        "import sys,importlib.util\n"
        f"p={path!r}\n"
        "spec=importlib.util.spec_from_file_location('m',p)\n"
        "m=importlib.util.module_from_spec(spec)\n"
        "sys.modules['m']=m\n"
        "spec.loader.exec_module(m)\n"
        "print('CHROME=',m._paths.CHROME)\n"
    )
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=120)
    if r.returncode != 0:
        tail = (r.stderr or "").strip().split("\n")[-1]
        return "FAIL: " + tail[:80]
    out = (r.stdout or "").strip()
    return out if "CHROME=" in out else "NO-OUTPUT"


def main():
    bad = 0
    for name in FILES:
        p = os.path.join(HERE, name)
        if not os.path.isfile(p):
            print(f"  !! 缺文件 {name}")
            bad += 1
            continue
        r = fix(p)
        v = verify(p) if r == "fixed" else "-"
        flag = "OK " if v.startswith("CHROME=") else "BAD"
        if not v.startswith("CHROME="):
            bad += 1
        print(f"  [{flag}] {name:<34}{r:<8}{v}")
    print(f"\n失败 {bad} 个")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

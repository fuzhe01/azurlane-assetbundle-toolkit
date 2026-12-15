# -*- coding: utf-8 -*-
"""SIREN 复用画廊 Live2D：全量 266 皮肤批量 extract + apply + verify。

用法：
  py -3 scripts/diag/siren_bulk_reuse.py --map-only      # 只生成映射表并打印（只读）
  py -3 scripts/diag/siren_bulk_reuse.py                 # 全量执行（含 4 个试点跳过）
  py -3 scripts/diag/siren_bulk_reuse.py --limit 3       # 只处理前 3 个（小样本）
  py -3 scripts/diag/siren_bulk_reuse.py --verify-only   # 只跑全量 verify

判据（全量结束打印唯一汇总行）：
  BULK_REUSE_SUMMARY total=266 done=N fail=0 verify_ok=N  → 成功
  任一 fail>0 或汇总行缺失                                 → 失败
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GALLERY = ROOT / "Output" / "Live2D"
BUNDLE_DIR = ROOT / "files" / "AssetBundles" / "live2d"
SIREN = ROOT / "third_party" / "siren"
EXTRACT_JS = SIREN / "scripts" / "extract.js"
REUSE_PY = ROOT / "scripts" / "diag" / "siren_reuse_gallery_l2d.py"
MAP_FILE = ROOT / ".diag" / "siren_bulk_map.json"
LOG = ROOT / ".diag" / "siren_bulk_reuse.log"

# 已导入且 verify 全绿、运行时实播通过的试点，不重复 extract（会污染画廊硬链文件）
PILOTS = {"feiteliekaer_4", "ougen_8", "abeikelongbi_3", "z23"}


def char_name(model_id: str) -> str:
    """skin_id -> 角色目录名：先去 _hx，再去尾数字（顺序反了会错）。"""
    s = re.sub(r"_hx$", "", model_id)
    s = re.sub(r"_\d+$", "", s)
    return s


def build_map() -> list[dict]:
    rows = []
    for p in sorted(GALLERY.iterdir()):
        if not p.is_dir():
            continue
        skin = p.name
        bundle = BUNDLE_DIR / skin
        rows.append({
            "skin": skin,
            "char": char_name(skin),
            "bundle": str(bundle),
            "out_dir": str(SIREN / "models" / char_name(skin) / skin),
            "pilot": skin in PILOTS,
        })
    return rows


def save_map(rows: list[dict]) -> None:
    MAP_FILE.parent.mkdir(parents=True, exist_ok=True)
    MAP_FILE.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")


def run(cmd: list[str]) -> int:
    print(f"  $ {' '.join(cmd)}", flush=True)
    p = subprocess.run(cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
    for line in p.stdout.splitlines():
        if line.startswith("[progress]"):
            continue  # 不发进度噪音
        print("    " + line, flush=True)
    return p.returncode


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--map-only", action="store_true")
    ap.add_argument("--verify-only", action="store_true")
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()

    rows = build_map()
    save_map(rows)
    print(f"MAP total={len(rows)} pilots={sum(r['pilot'] for r in rows)} todo={sum(not r['pilot'] for r in rows)}", flush=True)
    for r in rows:
        print(f"  {r['skin']:<28} -> char={r['char']:<20} bundle={'OK' if Path(r['bundle']).exists() else 'MISSING'} pilot={r['pilot']}", flush=True)
    if args.map_only:
        print(f"BULK_REUSE_SUMMARY map_only total={len(rows)} done=0 fail=0 verify_ok=0", flush=True)
        return 0

    todo = [r for r in rows if not r["pilot"]]
    # 续跑：已 apply+verify 通过的皮肤（备份目录存在且当前 verify exit 0）跳过，避免重复 extract 污染。
    resume_skip = []
    still_todo = []
    for r in todo:
        skin = r["skin"]
        vp = subprocess.run([sys.executable, str(REUSE_PY), skin, "--verify"],
                            cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if vp.returncode == 0:
            resume_skip.append(skin)
        else:
            still_todo.append(r)
    if resume_skip:
        print(f"BULK_RESUME skip_already_verified={len(resume_skip)}: {resume_skip[:8]}...", flush=True)
    todo = still_todo
    if args.limit:
        todo = todo[: args.limit]
    print(f"BULK_START total={len(rows)} todo={len(todo)}", flush=True)

    done = fail = verify_ok = 0
    for i, r in enumerate(todo, 1):
        skin = r["skin"]
        print(f"[{i}/{len(todo)}] {skin}", flush=True)
        try:
            # 1) extract 到 SIREN 角色目录
            rc = run(["node", str(EXTRACT_JS), r["bundle"], r["out_dir"]])
            if rc != 0:
                print(f"  FAIL extract rc={rc}", flush=True)
                fail += 1
                continue
            # 2) apply 硬链替换
            rc = run([sys.executable, str(REUSE_PY), skin, "--apply"])
            if rc != 0:
                print(f"  FAIL apply rc={rc}", flush=True)
                fail += 1
                continue
            # 3) verify 必须 exit 0
            rc = run([sys.executable, str(REUSE_PY), skin, "--verify"])
            if rc != 0:
                print(f"  FAIL verify rc={rc}", flush=True)
                fail += 1
                continue
            verify_ok += 1
            done += 1
            print(f"  OK {skin}", flush=True)
        except Exception as e:
            print(f"  FAIL exception {e!r}", flush=True)
            fail += 1

    # 全量 verify（含试点）
    if not args.limit and not args.verify_only:
        print("BULK_VERIFY_ALL", flush=True)
        for r in rows:
            rc = run([sys.executable, str(REUSE_PY), r["skin"], "--verify"])
            if rc != 0:
                print(f"  FAIL verify_all {r['skin']} rc={rc}", flush=True)
                fail += 1
    elif args.verify_only:
        print("BULK_VERIFY_ALL", flush=True)
        for r in rows:
            rc = run([sys.executable, str(REUSE_PY), r["skin"], "--verify"])
            if rc != 0:
                print(f"  FAIL verify_all {r['skin']} rc={rc}", flush=True)
                fail += 1

    summary = f"BULK_REUSE_SUMMARY total={len(rows)} done={done} fail={fail} verify_ok={verify_ok}"
    print(summary, flush=True)
    return 1 if fail else 0


if __name__ == "__main__":
    sys.exit(main())

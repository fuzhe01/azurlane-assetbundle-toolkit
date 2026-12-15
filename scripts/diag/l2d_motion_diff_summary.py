#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""对比画廊烘焙产物与 SIREN 自烘产物里同名 motion3.json 的差异（只打摘要，不打印曲线数据）。

用法:
    py -3 scripts/diag/l2d_motion_diff_summary.py <gallery_dir_model> <siren_dir_model> [--limit N]

例:
    py -3 scripts/diag/l2d_motion_diff_summary.py \
        Output/Live2D/feiteliekaer_4 third_party/siren/models/feiteliekaer/feiteliekaer_4 --limit 10
"""
from __future__ import annotations

import argparse
import io
import json
import os
import sys


def load(path: str) -> dict:
    with io.open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def curve_map(doc: dict) -> dict[str, list]:
    return {c["Id"]: c.get("Segments") or [] for c in doc.get("Curves") or []}


def summarize(name: str, a_dir: str, b_dir: str) -> dict:
    pa = os.path.join(a_dir, "motions", name)
    pb = os.path.join(b_dir, "motions", name)
    if not os.path.exists(pa) or not os.path.exists(pb):
        return {"name": name, "status": "missing", "a": os.path.exists(pa), "b": os.path.exists(pb)}
    A, B = load(pa), load(pb)
    ca, cb = curve_map(A), curve_map(B)
    only_a = sorted(set(ca) - set(cb))
    only_b = sorted(set(cb) - set(ca))
    common = set(ca) & set(cb)
    identical = [k for k in common if ca[k] == cb[k]]
    differing = sorted(k for k in common if ca[k] != cb[k])
    ka, kb = set(A.keys()), set(B.keys())
    return {
        "name": name,
        "status": "ok",
        "a_keys": sorted(ka),
        "b_keys": sorted(kb),
        "a_meta": sorted((A.get("Meta") or {}).keys()),
        "b_meta": sorted((B.get("Meta") or {}).keys()),
        "a_curves": len(ca),
        "b_curves": len(cb),
        "only_a": len(only_a),
        "only_b": len(only_b),
        "identical": len(identical),
        "differing": len(differing),
        "differing_ids": differing[:12],
        "only_b_ids": only_b[:12],
        "a_bytes": os.path.getsize(pa),
        "b_bytes": os.path.getsize(pb),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("a_dir", help="画廊模型目录（含 motions/）")
    ap.add_argument("b_dir", help="SIREN 模型目录（含 motions/）")
    ap.add_argument("--limit", type=int, default=8, help="只打印前 N 个文件的明细+总计")
    ap.add_argument("--all", action="store_true", help="逐文件明细全打印（默认只打前 N）")
    args = ap.parse_args()

    names = sorted(os.listdir(os.path.join(args.a_dir, "motions")))
    rows = []
    for i, n in enumerate(names):
        r = summarize(n, args.a_dir, args.b_dir)
        rows.append(r)
        if args.all or i < args.limit:
            print(json.dumps(r, ensure_ascii=False))

    ok = [r for r in rows if r["status"] == "ok"]
    print("\n=== 总计 ===")
    print(f"文件数 {len(rows)}  (对齐 {len(ok)})")
    print(f"顶层键不一致 {sum(1 for r in ok if r['a_keys'] != r['b_keys'])}")
    print(f"Meta 键不一致 {sum(1 for r in ok if r['a_meta'] != r['b_meta'])}")
    print(f"曲线集合相同 {sum(1 for r in ok if not r['only_a'] and not r['only_b'] and not r['differing'])}")
    print(f"有 only_a 的文件 {sum(1 for r in ok if r['only_a'])}")
    print(f"有 only_b 的文件 {sum(1 for r in ok if r['only_b'])}")
    print(f"有 differing 的文件 {sum(1 for r in ok if r['differing'])}")
    print(f"only_a 总数 {sum(r['only_a'] for r in ok)}")
    print(f"only_b 总数 {sum(r['only_b'] for r in ok)}")
    print(f"differing 总数 {sum(r['differing'] for r in ok)}")
    print(f"字节 A={sum(r['a_bytes'] for r in ok)} B={sum(r['b_bytes'] for r in ok)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

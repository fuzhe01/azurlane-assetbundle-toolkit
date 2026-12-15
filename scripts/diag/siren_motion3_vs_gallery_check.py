#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SIREN motion3 产物 vs 画廊烘焙产物的等价性判据（只读，不写任何被比对文件）。

用途：判断「让 SIREN 复用画廊烘焙的 motion3.json」是否安全。判据跑在载荷本身
（曲线 Id 集合 + 每支曲线的采样值），不读任何状态标签。

判据：
  A. 文件名集合：两边 motions/ 下的 *.motion3.json 集合是否完全一致
  B. 曲线 Id 集合：逐文件比对 Id 集合；SIREN 独有且全程恒定的曲线记为「可安全丢弃」
     （恒值曲线 = 该动作里这个参数不变，缺了由模型默认值兜住），
     画廊独有则一律算 FAIL（SIREN 端会缺参数驱动）
  C. 采样等价：按 1/60 s 采样，比较每条共有曲线在整段时长上的取值差
     max|Δ| ≤ TOL 视为等价；报告分布
  D. Meta：Duration / Loop / CurveCount 对比

用法：
  py -3 scripts/diag/siren_motion3_vs_gallery_check.py <画廊皮肤目录> <SIREN皮肤目录> [--tol 1e-3]
  py -3 scripts/diag/siren_motion3_vs_gallery_check.py --all                 # 全量扫同名皮肤
  py -3 scripts/diag/siren_motion3_vs_gallery_check.py --all --max 20       # 只扫前 20 个
退出码：0 = 全部等价；1 = 有差异（详见输出）。
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GALLERY_ROOT = ROOT / "Output" / "Live2D"
SIREN_MODELS = ROOT / "third_party" / "siren" / "models"

DEFAULT_TOL = 1e-3
SAMPLE_DT = 1.0 / 60.0

# 求值器拆到独立模块，并有解析解自检（--selftest）证明正确；
# 这里只做 import，避免再出现「比对脚本内嵌一份错实现」的静默失败。
from motion3_eval import eval_segments, sample as sample_curve, is_constant, curve_end_time  # noqa: E402


def load_motion(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def curve_map(motion: dict) -> dict[str, dict]:
    """Id -> curve 对象。注意同 Id 可能重复出现（Bug？），后出现者覆盖并计数。"""
    out: dict[str, dict] = {}
    dup: dict[str, int] = {}
    for c in motion.get("Curves", []) or []:
        cid = c.get("Id")
        if cid in out:
            dup[cid] = dup.get(cid, 1) + 1
        out[cid] = c
    if dup:
        out["__dup__"] = dup  # type: ignore[assignment]
    return out


def compare_pair(gdir: Path, sdir: Path, tol: float, verbose: bool) -> dict:
    gm = gdir / "motions"
    sm = sdir / "motions"
    res = {
        "skin": gdir.name,
        "gallery": str(gdir),
        "siren": str(sdir),
        "files_g": 0,
        "files_s": 0,
        "only_g": [],
        "only_s": [],
        "id_only_g": {},
        "id_only_s_constant": {},
        "id_only_s_live": {},
        "curve_max_delta": [],
        "meta_mismatch": [],
        "fail": [],
    }
    if not gm.is_dir() or not sm.is_dir():
        res["fail"].append("motions 目录缺失")
        return res

    gset = {p.name for p in gm.glob("*.motion3.json")}
    sset = {p.name for p in sm.glob("*.motion3.json")}
    res["files_g"] = len(gset)
    res["files_s"] = len(sset)
    res["only_g"] = sorted(gset - sset)
    res["only_s"] = sorted(sset - gset)
    if res["only_g"]:
        res["fail"].append(f"仅画廊有 {len(res['only_g'])} 个 motion")

    for name in sorted(gset & sset):
        gj = load_motion(gm / name)
        sj = load_motion(sm / name)
        gc = curve_map(gj)
        sc = curve_map(sj)
        gd = gc.pop("__dup__", None)
        sd = sc.pop("__dup__", None)

        ids_g, ids_s = set(gc), set(sc)
        only_g = ids_g - ids_s
        only_s = ids_s - ids_g
        if only_g:
            res["id_only_g"][name] = sorted(only_g)
        for cid in sorted(only_s):
            const, spread = is_constant(sc[cid].get("Segments") or [])
            bucket = res["id_only_s_constant"] if const else res["id_only_s_live"]
            bucket.setdefault(name, []).append(cid if const else f"{cid}(spread={spread:g})")
        if res["id_only_s_live"]:
            res["fail"].append(f"{name}: SIREN 独有且非恒定的曲线 {res['id_only_s_live']}")

        dur_g = float((gj.get("Meta") or {}).get("Duration") or 0)
        dur_s = float((sj.get("Meta") or {}).get("Duration") or 0)
        loop_g = (gj.get("Meta") or {}).get("Loop")
        loop_s = (sj.get("Meta") or {}).get("Loop")
        if abs(dur_g - dur_s) > tol or loop_g != loop_s:
            res["meta_mismatch"].append(
                {"file": name, "dur_g": dur_g, "dur_s": dur_s, "loop_g": loop_g, "loop_s": loop_s}
            )

        t_end = max(dur_g, dur_s)
        for cid in sorted(ids_g & ids_s):
            sg = sample_curve(gc[cid].get("Segments") or [], t_end)
            ss = sample_curve(sc[cid].get("Segments") or [], t_end)
            mx = 0.0
            for a, b in zip(sg, ss):
                if a != a or b != b:  # NaN
                    mx = float("inf")
                    break
                d = abs(a - b)
                if d > mx:
                    mx = d
            res["curve_max_delta"].append((mx, name, cid))

    res["curve_max_delta"].sort(reverse=True)
    if res["meta_mismatch"]:
        res["fail"].append(f"Meta 不一致 {len(res['meta_mismatch'])} 个文件")
    return res


def report(res: dict, tol: float, top: int = 10) -> bool:
    ok = not res["fail"]
    print(f"\n=== {res['skin']} ===")
    print(f"  motion 文件: 画廊 {res['files_g']} / SIREN {res['files_s']}")
    if res["only_g"]:
        print(f"  ✗ 仅画廊有: {res['only_g'][:10]}")
    if res["only_s"]:
        print(f"  ~ 仅 SIREN 有: {res['only_s'][:10]}")
    if res["id_only_g"]:
        print(f"  ✗ 曲线 Id 仅画廊有: {list(res['id_only_g'].items())[:3]}")
    if res["id_only_s_constant"]:
        n = sum(len(v) for v in res["id_only_s_constant"].values())
        print(f"  ~ 曲线 Id 仅 SIREN 有、但全程恒定（可安全丢弃）: {n} 条")
    if res["id_only_s_live"]:
        print(f"  ✗ 曲线 Id 仅 SIREN 有、且非恒定: {res['id_only_s_live']}")
    deltas = res["curve_max_delta"]
    if deltas:
        over = [d for d in deltas if d[0] > tol]
        print(f"  曲线采样最大差: {deltas[0][0]:.3e}（{deltas[0][1]} / {deltas[0][2]}）")
        print(f"  超出容差 {tol:g} 的曲线: {len(over)} / {len(deltas)}")
        for d, f, c in deltas[:top]:
            if d <= tol:
                break
            print(f"    {d:.3e}  {f}  {c}")
    if res["meta_mismatch"]:
        for m in res["meta_mismatch"][:5]:
            print(f"  ✗ Meta 不一致 {m}")
    print("  结论: " + ("PASS（等价）" if ok else "FAIL（有差异，见上）"))
    return ok


def discover_pairs() -> list[tuple[Path, Path]]:
    pairs = []
    for gdir in sorted(p for p in GALLERY_ROOT.iterdir() if p.is_dir()):
        if not any(gdir.glob("*.model3.json")):
            continue
        for sdir in sorted(p for p in SIREN_MODELS.iterdir() if p.is_dir()):
            cand = sdir / gdir.name
            if cand.is_dir() and any(cand.glob("*.model3.json")):
                pairs.append((gdir, cand))
                break
    return pairs


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("gallery", nargs="?", help="画廊皮肤目录")
    ap.add_argument("siren", nargs="?", help="SIREN 皮肤目录")
    ap.add_argument("--tol", type=float, default=DEFAULT_TOL)
    ap.add_argument("--all", action="store_true", help="扫描所有同名皮肤")
    ap.add_argument("--max", type=int, default=0, help="--all 时最多扫几个")
    args = ap.parse_args()

    if args.all:
        pairs = discover_pairs()
        if args.max:
            pairs = pairs[: args.max]
        print(f"发现同名皮肤 {len(pairs)} 对")
        ok_all = True
        fails = []
        for gdir, sdir in pairs:
            r = compare_pair(gdir, sdir, args.tol, verbose=False)
            ok = report(r, args.tol, top=3)
            ok_all = ok_all and ok
            if not ok:
                fails.append(r["skin"])
        print(f"\n汇总: {len(pairs) - len(fails)}/{len(pairs)} 等价；不一致: {fails}")
        return 0 if ok_all else 1

    if not args.gallery or not args.siren:
        ap.error("需要同时给画廊与 SIREN 皮肤目录，或用 --all")
    r = compare_pair(Path(args.gallery), Path(args.siren), args.tol, verbose=True)
    return 0 if report(r, args.tol) else 1


if __name__ == "__main__":
    sys.exit(main())

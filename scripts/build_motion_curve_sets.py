# -*- coding: utf-8 -*-
"""build_motion_curve_sets.py — 产出「每个动作组驱动哪些参数」的离线表。

为什么需要它（T3 根因）：
  前端 `_writeDefaults` 原来用 `paramSets[g]`，那是 `mm.createMotion` **异步登记**的，
  只有**播放过**的组才有条目 ⇒ **从没播过的待机组拿不到曲线集**
  ⇒ `_writeDefaults` 直接 `return -1`，清理**从未执行**。
  实测 `_wdvDbg` = `NO_PARAMSETS:idle2`。

  而曲线集在 **motion3.json 里本来就有**（每条 Curves 的 Id），不需要运行时登记。
  ⇒ 离线预生成一份 `{模型: {动作组: [参数名...]}}`，前端直接读。

输出：`Output/gallery_v2/motion_curve_sets.json`
     { 模型key: { 动作组: ["ParamXXX", ...] } }

用法:
  py -3 scripts/build_motion_curve_sets.py            # 全量
  py -3 scripts/build_motion_curve_sets.py --check    # 只统计
  py -3 scripts/build_motion_curve_sets.py --ship ougen_8
"""
import argparse
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
import paths as P  # noqa: E402

DST = os.path.join(P.GALLERY_OUT, "motion_curve_sets.json")


def build(ship):
    """返回 {动作组: [参数名...]}；无 motion 目录返回 None。"""
    mdir = os.path.join(P.LIVE2D_OUT, ship, "motion")
    if not os.path.isdir(mdir):
        return None
    out = {}
    for fn in sorted(os.listdir(mdir)):
        if not fn.endswith(".motion3.json") or "bak" in fn:
            continue
        group = fn.replace(".motion3.json", "")
        try:
            with open(os.path.join(mdir, fn), encoding="utf-8") as f:
                d = json.load(f)
        except Exception:
            continue
        params = []
        seen = set()
        for c in d.get("Curves", []):
            if str(c.get("Target") or "") != "Parameter":
                continue
            pid = str(c.get("Id") or "").replace("Parameters/", "")
            if pid and pid not in seen:
                seen.add(pid)
                params.append(pid)
        if params:
            out[group] = params
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="只统计不写盘")
    ap.add_argument("--ship", default=None, help="只处理单个模型")
    args = ap.parse_args()

    if not os.path.isdir(P.LIVE2D_OUT):
        print(f"!! 产物目录不存在: {P.LIVE2D_OUT}", file=sys.stderr)
        return 2

    ships = [args.ship] if args.ship else sorted(
        d for d in os.listdir(P.LIVE2D_OUT)
        if os.path.isdir(os.path.join(P.LIVE2D_OUT, d))
    )
    print(f"扫描 {len(ships)} 个模型 …")

    data = {}
    n_groups = 0
    n_params = 0
    fail = []
    for ship in ships:
        r = build(ship)
        if r is None:
            fail.append((ship, "无 motion 目录"))
            continue
        if not r:
            fail.append((ship, "无有效动作组"))
            continue
        data[ship] = r
        n_groups += len(r)
        n_params += sum(len(v) for v in r.values())

    print(f"\n模型 {len(data)} 个 / 动作组 {n_groups} 个 / 参数引用 {n_params} 条")
    if fail:
        print(f"跳过 {len(fail)} 个: {fail[:6]}")

    if args.ship and data:
        s = args.ship
        groups = data.get(s) or {}
        print(f"\n{s} 抽样（前 6 组）:")
        for g in list(groups)[:6]:
            print(f"  {g:<16} {len(groups[g])} 个参数  {groups[g][:4]}…")

    if args.check:
        print("\n（--check 模式，未写盘）")
        return 0

    os.makedirs(os.path.dirname(DST), exist_ok=True)
    with open(DST, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    print(f"\n✅ 写入 {DST}  ({os.path.getsize(DST)/1024:.1f} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
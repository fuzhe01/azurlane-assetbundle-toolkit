# -*- coding: utf-8 -*-
"""
让 SIREN 复用水晶画廊已烘焙的 Live2D 资产，避免 SIREN 侧重复烘焙出第二份。

方案 B（保留 SIREN 运行时语义）：
  - moc3       : 画廊与 SIREN 逐字节相同 -> 替换为指向画廊文件的硬链（省一份 ~12.8MB）
  - motions/*  : 文件名集合相同、数据等价（重序列化差异）-> 替换为指向画廊 motion3 的硬链
  - textures/* : 分辨率相同、像素最大差 1/255 -> 替换为指向画廊贴图的硬链（省 ~22% 体积）
  保留 SIREN 侧：model3.json(17 组结构) / physics3.json / defaults / l2d / interaction /
                fades / char / inventory —— 这些是 SIREN 运行时强依赖，画廊版形态不同。

用法：
  py -3 scripts/diag/siren_reuse_gallery_l2d.py <model_id> --dry-run
  py -3 scripts/diag/siren_reuse_gallery_l2d.py <model_id> --apply
  py -3 scripts/diag/siren_reuse_gallery_l2d.py <model_id> --verify
  py -3 scripts/diag/siren_reuse_gallery_l2d.py <model_id> --restore

判据（--verify，全部满足才 exit 0）：
  1. 每个被替换文件在 SIREN 路径的 st_ino == 画廊对应文件的 st_ino 且 st_nlink>=2
  2. 每个被替换文件 sha256 与画廊对应文件逐字节相同
  3. SIREN 保留的元数据 sha256 与备份一致（未被本次替换改动）
  4. moc3 在替换前逐字节相同（阴性对照：若不同，--apply 拒绝硬链）
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GALLERY = ROOT / "Output" / "Live2D"
SIREN = ROOT / "third_party" / "siren" / "models"
BACKUP = ROOT / ".diag" / "siren_reuse_backup"

# 保留不动的 SIREN 元数据（替换后 sha256 必须与备份一致）
KEEP_META = [
    "{id}.model3.json", "{id}.physics3.json", "{id}.defaults.json",
    "{id}.l2d.json", "{id}.interaction.json", "{id}.fades.json",
    "{id}.char.json", "{id}.inventory.json",
]


def char_name(model_id: str) -> str:
    import re
    # 与 extract.js 的归档路径对齐：先去 _hx，再去尾数字。
    # 否则 abeikelongbi_3_hx 会被错推成 abeikelongbi_3_hx（去不掉），
    # 而 extract 产物在 models/abeikelongbi/abeikelongbi_3_hx，导致 plan() 读空目录。
    s = re.sub(r"_hx$", "", model_id)
    return re.sub(r"_\d+$", "", s)


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def paths(model_id: str):
    g = GALLERY / model_id
    s = SIREN / char_name(model_id) / model_id
    b = BACKUP / model_id
    return g, s, b


def plan(model_id: str) -> list[dict]:
    """生成替换计划。每项 {kind, gpath, spath, bpath, action}"""
    g, s, b = paths(model_id)
    items: list[dict] = []

    # moc3：强制逐字节相同才硬链
    moc = f"{model_id}.moc3"
    items.append(dict(kind="moc3", g=g / moc, s=s / moc, b=b / moc,
                      strict_equal=True))

    # motions：文件名集合必须一致
    gm = sorted(p.name for p in (g / "motions").glob("*.motion3.json"))
    sm = sorted(p.name for p in (s / "motions").glob("*.motion3.json"))
    if gm != sm:
        raise SystemExit(f"FAIL motions 文件名集合不一致: gallery={len(gm)} siren={len(sm)} "
                         f"gallery-only={set(gm)-set(sm)} siren-only={set(sm)-set(gm)}")
    for name in gm:
        items.append(dict(kind="motion", g=g / "motions" / name,
                          s=s / "motions" / name, b=b / "motions" / name,
                          strict_equal=False))

    # textures：文件名集合必须一致
    gt = sorted(p.name for p in (g / "textures").glob("*.png"))
    st = sorted(p.name for p in (s / "textures").glob("*.png"))
    if gt != st:
        raise SystemExit(f"FAIL textures 文件名集合不一致: gallery={gt} siren={st}")
    for name in gt:
        items.append(dict(kind="texture", g=g / "textures" / name,
                          s=s / "textures" / name, b=b / "textures" / name,
                          strict_equal=False))

    return items


def do_dry_run(model_id: str, items: list[dict]):
    print(f"[DRY-RUN] model={model_id}")
    print(f"  gallery = {paths(model_id)[0]}")
    print(f"  siren   = {paths(model_id)[1]}")
    print(f"  backup  = {paths(model_id)[2]}")
    by_kind: dict[str, int] = {}
    for it in items:
        by_kind[it["kind"]] = by_kind.get(it["kind"], 0) + 1
        if it["strict_equal"]:
            same = it["g"].exists() and it["s"].exists() and sha256(it["g"]) == sha256(it["s"])
            print(f"  {it['kind']:8s} {it['s'].name}: strict_equal={same}")
    print(f"  合计 {len(items)} 文件 {by_kind}")
    print("  保留不动:", ", ".join(t.format(id=model_id) for t in KEEP_META))


def do_apply(model_id: str, items: list[dict]):
    g, s, b = paths(model_id)
    # 备份 SIREN 原文件（被替换的 + 保留元数据），用 copy2 保留独立 inode
    n = 0
    for it in items:
        it["b"].parent.mkdir(parents=True, exist_ok=True)
        if not it["b"].exists():
            shutil.copy2(it["s"], it["b"])
        # 阴性对照：moc3 必须逐字节相同才允许硬链
        if it["strict_equal"] and sha256(it["g"]) != sha256(it["b"]):
            raise SystemExit(f"FAIL 备份的 moc3 与画廊不同，拒绝硬链: {it['s']}")
    # 保留元数据也备份一份，供 --verify 证明「未被本次替换改动」
    for tpl in KEEP_META:
        name = tpl.format(id=model_id)
        sp, bp = s / name, b / name
        if sp.exists() and not bp.exists():
            bp.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(sp, bp)
    # 逐个 os.remove + os.link（画廊文件为源）
    for it in items:
        if it["s"].exists():
            os.remove(it["s"])
        os.link(it["g"], it["s"])
        n += 1
    print(f"[APPLY] {model_id}: {n} 文件已替换为画廊硬链")
    print(f"  备份位于 {b}（可 --restore）")


def do_verify(model_id: str, items: list[dict]) -> bool:
    g, s, b = paths(model_id)
    ok = True
    checked = 0
    for it in items:
        if not (it["g"].exists() and it["s"].exists()):
            print(f"  FAIL 缺失 {it['s']}")
            ok = False
            continue
        gs, ss = os.stat(it["g"]), os.stat(it["s"])
        cond_ino = gs.st_ino == ss.st_ino and ss.st_nlink >= 2
        if not cond_ino:
            print(f"  FAIL 硬链未生效 {it['s'].relative_to(ROOT)}: "
                  f"g_ino={gs.st_ino} s_ino={ss.st_ino} s_nlink={ss.st_nlink}")
            ok = False
        # sha256 与画廊一致（按路径读，不走 inode 缓存）
        if sha256(it["g"]) != sha256(it["s"]):
            print(f"  FAIL 内容漂移 {it['s'].relative_to(ROOT)}")
            ok = False
        checked += 1
    # 保留元数据未改动：与备份比对
    # 注意：extract 会正常降级跳过部分元数据（如 moc3 参数表解析失败时跳过 defaults.json，
    # 见 extract/api.js 的 warn「moc3 参数表(min/max/defaults)解析失败，跳过 defaults.json」）；
    # do_apply 也只在 sp 存在时才备份。故「sp 和 bp 都不存在」= 本来就没有，不算失败；
    # 只有「sp 没有但 bp 有」= 文件被删，才是真失败。前端运行时不读 defaults.json。
    g, s, b = paths(model_id)
    for tpl in KEEP_META:
        name = tpl.format(id=model_id)
        sp, bp = s / name, b / name
        if not sp.exists():
            if bp.exists():
                print(f"  FAIL 保留文件缺失但备份仍在（疑似被删） {sp}")
                ok = False
            continue
        if bp.exists() and sha256(sp) != sha256(bp):
            print(f"  FAIL 保留元数据被改动 {sp}")
            ok = False
    print(f"[VERIFY] {model_id}: {checked}/{len(items)} 硬链文件校验"
          f"{'全部通过' if ok else '存在失败'}")
    return ok


def do_restore(model_id: str, items: list[dict]):
    g, s, b = paths(model_id)
    if not b.exists():
        raise SystemExit(f"FAIL 无备份: {b}")
    n = 0
    for it in items:
        if it["b"].exists():
            if it["s"].exists():
                os.remove(it["s"])
            shutil.copy2(it["b"], it["s"])  # copy 会断硬链，得到独立 inode
            n += 1
    print(f"[RESTORE] {model_id}: {n} 文件从备份还原（独立副本）")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("model_id")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--restore", action="store_true")
    args = ap.parse_args()

    items = plan(args.model_id)
    if args.apply:
        do_apply(args.model_id, items)
    elif args.verify:
        sys.exit(0 if do_verify(args.model_id, items) else 1)
    elif args.restore:
        do_restore(args.model_id, items)
    else:
        do_dry_run(args.model_id, items)


if __name__ == "__main__":
    main()

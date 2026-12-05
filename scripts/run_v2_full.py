# -*- coding: utf-8 -*-
"""
v2 全量批处理驱动：先 Spine 全量提取，再静态立绘全量合成。
支持断点续跑（输出已存在则跳过），错误写入日志，进度实时落盘。

用法（建议后台分离进程运行）:
  py -3 scripts/run_v2_full.py               # 两阶段全量
  py -3 scripts/run_v2_full.py --only spine  # 只跑 Spine
  py -3 scripts/run_v2_full.py --only static # 只跑静态
"""
import argparse
import os
import subprocess
import sys
import time

# Windows 分离进程 stdout 默认 GBK，print('✓') 会 UnicodeEncodeError 导致全量假失败
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")
_SUBPROC_ENV = {**os.environ, "PYTHONIOENCODING": "utf-8"}

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PY = sys.executable
STATIC_OUT = os.path.join(ROOT, "Output", "Paintings_v2")
SPINE_OUT = os.path.join(ROOT, "Output", "Spine_v2")
BASELINE_DIR = os.path.join(ROOT, "Output", "Paintings_Synthesized")
PAINTING_DIR = os.path.join(ROOT, "files", "AssetBundles", "painting")
PROGRESS_LOG = os.path.join(ROOT, "Output", "run_v2_full.progress.log")
ERROR_LOG = os.path.join(ROOT, "Output", "run_v2_full.errors.log")


def log(msg):
    line = f"[{time.strftime('%H:%M:%S')}] {msg}"
    print(line, flush=True)
    with open(PROGRESS_LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


# 🔴 2026-12-05：是否跳过 `_hx`（和谐版立绘）。默认 True = 不导出和谐版。
# 由 main() 根据 `--include-hx`（或 `AL_INCLUDE_HX=1`）翻转。
SKIP_HX = True


def baseline_targets():
    """合成目标主皮肤名。

    根因修复：旧版只从 v1 基线目录取名，导致 v1 里没有的皮肤（联动舰 2b/a2 等
    约 180 个真实主皮肤）永远不会被合成。改为以真实源包
    files/AssetBundles/painting/ 为准枚举主皮肤包（排除部件纹理包 _tex、资源包
    _res、投影层 _dark_shadow、表情差分 _face），并与旧基线取并集，保证不回退。
    """
    names = set()
    # 非主皮肤的部件/材质/杂项 bundle 名后缀（不带 _tex 但仍是子部件）
    PART_SUFFIX = ("_rw", "_bj", "_front", "_jz", "_bg", "_shadow", "_shophx", "_mat")

    def is_main(fn):
        if fn.endswith("_tex") or fn.endswith("_res"):
            return False
        if "_dark_shadow" in fn or "_face" in fn:
            return False
        if fn == "mat" or fn.startswith("mat_"):
            return False
        if any(fn.endswith(s) for s in PART_SUFFIX):
            return False
        # 🔴 2026-12-05：默认排除 `_hx`（和谐版立绘），用户裁定「不需要接入被和谐的资源」。
        # ## `_hx` 是什么（两份独立证据）
        # · `unity-assetbundle-painting-restore` 4.8 步：
        #   「和谐版（`_hx`）的遮挡条去掉后不会泄内容 —— 和谐处理本来就烤在 `_hx` 的底图里」
        # · `compose_paintings_v2.py:154`：
        #   「`_hx` 的做法是**替换其中一层**（`huajia_2_hx` 的 prefab = `[2B, 2M, 2T_hx]`）」
        # ⇒ `_hx` = 同一张画的和谐版（美术重烤 + 局部层替换），非 `_hx` 才是原版。
        # ## 为什么用「结尾」判断而不是 `in`
        # 后缀还会叠：`abuluqi_2_n_hx` / `2b_n_hx` 这类 `_n_hx` 也要一并排除。
        # ## 规模
        # 源包 painting/ 下 `_hx` 主包 **402 个**（装配清单 6~7KB，纹理在 _tex 包约 400KB）。
        # ## 反向跑全量
        # `--include-hx` 或不设 `SKIP_HX=0` 环境变量即可恢复旧行为。
        if SKIP_HX and (fn.endswith('_hx') or '_hx_' in fn):
            return False
        return True
    # 1) 真实源包：painting/<name>（不带 _tex/_res 后缀的即主皮肤包）
    if os.path.isdir(PAINTING_DIR):
        for fn in os.listdir(PAINTING_DIR):
            if not os.path.isfile(os.path.join(PAINTING_DIR, fn)):
                continue
            if is_main(fn):
                names.add(fn)
    # 2) 旧基线并集（兜底，防源包命名差异导致遗漏）
    # ⚠️ 这个目录**可以不存在**：产物早从 Paintings_Synthesized 改名叫 Paintings_v2 了，
    # 而这里一直无条件 listdir ⇒ --full（以及"增量清单缺失"那条路径）会直接
    # FileNotFoundError 把整个立绘阶段炸掉。源包那半边已经枚举过，缺兜底只是少了并集。
    if os.path.isdir(BASELINE_DIR):
        for fn in os.listdir(BASELINE_DIR):
            if not fn.endswith(".png"):
                continue
            base = fn[:-4]
            if "_dark_shadow" in base or "_face" in base:
                continue
            names.add(base)
    return sorted(names)


def run_spine():
    log("== 阶段1：Spine 全量提取 ==")
    d = os.path.join(ROOT, "files", "AssetBundles", "spinepainting")
    names = sorted(f for f in os.listdir(d)
                   if os.path.isfile(os.path.join(d, f)) and not f.endswith("_res"))
    todo = [n for n in names
            if not (os.path.isdir(os.path.join(SPINE_OUT, n))
                    and os.listdir(os.path.join(SPINE_OUT, n)))]
    log(f"spine 主包 {len(names)}，待提取 {len(todo)}")
    t0 = time.time()
    # 分批传给 extract_spine_v2（每批 25 个，避免单进程内存累积）
    # 这批按定义全是"正式区还没有该目录"的新皮肤 ⇒ 备份会是 0 份，
    # 但仍然要给 --bak：MANIFEST 就是"无前身可备份"的当场证据（写正式区不给 --bak 会被直接拒）。
    spine_bak = os.path.join(ROOT, "Output", "_OLD_bak",
                             "spine_full_" + time.strftime("%Y%m%d_%H%M"))
    failed_batches = 0
    for i in range(0, len(todo), 25):
        batch = todo[i:i + 25]
        p = subprocess.run([PY, os.path.join(HERE, "extract_spine_v2.py")] + batch
                           + ["--bak", spine_bak],
                           capture_output=True, text=True, encoding="utf-8",
                           errors="replace", env=_SUBPROC_ENV, creationflags=0x08000000)
        batch_failed = p.returncode != 0
        for ln in (p.stdout or "").splitlines():
            if ln.startswith("✗"):
                batch_failed = True
                with open(ERROR_LOG, "a", encoding="utf-8") as f:
                    f.write(f"[spine] {ln}\n")
        if p.returncode and p.stderr:
            with open(ERROR_LOG, "a", encoding="utf-8") as f:
                f.write(f"[spine] batch exit={p.returncode}: {p.stderr.strip()}\n")
        failed_batches += int(batch_failed)
        done = min(i + 25, len(todo))
        if done % 100 < 25 or done == len(todo):
            el = time.time() - t0
            log(f"spine 进度 {done}/{len(todo)}  用时 {el:.0f}s")
    log("Spine 阶段完成")
    log(f"Spine 阶段完成：失败批次 {failed_batches}")
    return failed_batches


def run_static(out_dir=None, redo=False, manifest=None, limit=0, faces=False, face_slots=None):
    """静态立绘全量合成。

    `out_dir` 指到临时目录、`redo=True` 不跳过已存在的产物 —— 这两个旗标是给
    「管线改了要整批重渲再换入」用的：默认写死正式目录 + 跳过已存在，
    对同一次修复的重渲来说等于 todo=0 直接空跑（换入流程要求先在临时目录渲染、
    经 painting_swap_in.py 的四道检查再进正式区，所以正式目录必须是只读的）。
    `manifest` 给路径时逐张记「新画布尺寸/原点/裁切偏移」，配合
    diag/painting_canvas_extent_scan.py（只读、按 rect 框算旧口径尺寸）就是全库普查。
    """
    out_dir = out_dir or STATIC_OUT
    log(f"== 阶段2：静态立绘全量合成 -> {out_dir}{'（redo，不跳过已存在）' if redo else ''} ==")
    targets = baseline_targets()
    todo = list(targets) if redo else [n for n in targets
                                       if not os.path.isfile(os.path.join(out_dir, n + ".png"))]
    if limit:
        todo = todo[:limit]
    log(f"目标 {len(targets)}，待合成 {len(todo)}")
    os.makedirs(out_dir, exist_ok=True)
    mf = None
    if manifest:
        mf = open(manifest, "w", encoding="utf-8")
        mf.write("skin\tnew_cw\tnew_ch\torigin_x\torigin_y\tcrop_x\tcrop_y\n")
    sys.path.insert(0, HERE)
    import compose_paintings_v2 as v2
    t0 = time.time()
    ok = fail = 0
    for i, n in enumerate(todo, 1):
        try:
            good = v2.compose(n, out_dir, faces="all" if faces else None)
        except Exception as e:
            good = False
            with open(ERROR_LOG, "a", encoding="utf-8") as f:
                f.write(f"[static] {n}: {type(e).__name__}: {e}\n")
        if good:
            ok += 1
        else:
            fail += 1
            with open(ERROR_LOG, "a", encoding="utf-8") as f:
                f.write(f"[static] {n}: 失败（无异常，部件为空或渲染全跳过）\n")
        if mf is not None:
            f_ = v2.LAST_CANVAS.get(n)
            if f_:
                ox, oy = f_["origin"]
                cw, ch = f_["canvas"]
                cx, cy = f_["crop"]
                mf.write(f"{n}\t{cw}\t{ch}\t{ox}\t{oy}\t{cx}\t{cy}\n")
        if i % 50 == 0 or i == len(todo):
            if mf is not None:
                mf.flush()
            el = time.time() - t0
            eta = el / i * (len(todo) - i)
            log(f"static 进度 {i}/{len(todo)}  ok={ok} fail={fail}  "
                f"用时 {el:.0f}s  预计剩余 {eta:.0f}s")
    if mf is not None:
        mf.close()

    # 🔴 2026-12-05：脸槽坐标落盘（前端靠它把表情贴片贴到脸上）
    if faces and getattr(v2, 'FACE_SLOTS', None):
        import json as _json
        sp = face_slots or os.path.join(out_dir, 'face_slots.json')
        merged = {}
        if os.path.isfile(sp):
            try:
                merged = _json.load(open(sp, encoding='utf-8')) or {}
            except Exception:
                merged = {}
        merged.update(v2.FACE_SLOTS)
        with open(sp, 'w', encoding='utf-8', newline='\n') as fh:
            _json.dump(merged, fh, ensure_ascii=False, indent=1, sort_keys=True)
        log(f"脸槽坐标本次 {len(v2.FACE_SLOTS)} 条 -> {sp}（累计 {len(merged)} 条）")
    log(f"静态阶段完成：ok={ok} fail={fail}")
    log("STATIC-DONE")        # 完成哨兵：崩溃/截断时这行不会出现
    return fail


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", choices=["spine", "static"])
    ap.add_argument("--out", default=None, help="静态阶段输出目录（默认正式区）")
    ap.add_argument("--redo", action="store_true", help="不跳过已存在的产物，整批重渲")
    ap.add_argument("--manifest", default=None, help="逐张取景事实 TSV 的输出路径")
    ap.add_argument("--limit", type=int, default=0, help="只跑前 N 张（样本先行用）")
    ap.add_argument("--faces", default=None,
                    help="all=同时导出表情差分（只裁到脸槽，省空间）")
    ap.add_argument("--face-slots", default=None,
                    help="脸槽坐标 JSON 路径（默认 <out>/face_slots.json）")
    ap.add_argument("--include-hx", action="store_true",
                    help="连 `_hx`（和谐版立绘）一起导出。默认**跳过** —— 用户 2026-12-05 裁定"
                         "「不需要接入被和谐的资源」。源包里有 402 个 `_hx` 主包。")
    args = ap.parse_args()
    # 🔴 2026-12-05：`_hx` 默认排除（见 is_main 里的注释）；本开关负责翻转。
    # 也支持环境变量 AL_INCLUDE_HX=1，方便批处理脚本不改命令行就切行为。
    global SKIP_HX
    SKIP_HX = not (args.include_hx or os.environ.get('AL_INCLUDE_HX', '').strip() in ('1', 'true', 'True'))
    log("== _hx（和谐版）：%s ==" % ("**包含**（--include-hx）" if not SKIP_HX else "已跳过（默认）"))
    failed = 0
    if args.only != "static":
        failed += run_spine()
    if args.only != "spine":
        failed += run_static(out_dir=args.out, redo=args.redo, manifest=args.manifest,
                             limit=args.limit,
                             faces=(args.faces == "all"), face_slots=args.face_slots)
    if failed:
        log(f"== 完成但失败 {failed} 项 ==")
        return 1
    log("== 全部完成 ==")
    return 0


if __name__ == "__main__":
    sys.exit(main())

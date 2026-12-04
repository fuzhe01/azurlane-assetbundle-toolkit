"""
把 Animator 真源转场时长（anim_state.json 的 fades）写进已导出的 motion3.json。

为什么不改 extract_motions.py：
  它把 FadeInTime/FadeOutTime 全局写死 0（见该文件 L585 注释），且那套曲线导出逻辑
  经过多轮审计，不该为了两个 Meta 字段去动它。本脚本做**幂等后处理**：
  只改 motion3.json 的 Meta.FadeInTime/FadeOutTime 两个字段，其它字节不动。

真源：anim_state.json[model].fades = {"default": 秒, "transitions": {clip: 秒}}
  clip 名 = motion3.json 文件名去掉 .motion3.json（如 touch_idle11）。

用法：
  py -3 scripts/diag/apply_motion_fades.py --name ougen_8       # 单模型验证
  py -3 scripts/diag/apply_motion_fades.py --all                # 全量
  py -3 scripts/diag/apply_motion_fades.py --all --out DIR      # 写到临时目录
"""
import argparse
import glob
import json
import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
ANIM_STATE = os.path.join(ROOT, 'Output', 'gallery_v2', 'anim_state.json')
LIVE2D_OUT = os.path.join(ROOT, 'Output', 'Live2D')


def apply_to_model(model, anim, src_dir, dst_dir):
    fades = (anim.get(model) or {}).get('fades')
    if not fades:
        return None
    trans = fades.get('transitions') or {}
    default = fades.get('default') or 0.5
    files = glob.glob(os.path.join(src_dir, model, '**', '*.motion3.json'), recursive=True)
    if not files:
        files = glob.glob(os.path.join(src_dir, model, '*.motion3.json'))
    changed = []
    for f in files:
        clip = os.path.basename(f)[:-len('.motion3.json')]
        fade = trans.get(clip, default)
        data = json.load(open(f, encoding='utf-8'))
        meta = data.get('Meta')
        if not meta:
            continue
        old_in = meta.get('FadeInTime')
        old_out = meta.get('FadeOutTime')
        if old_in == fade and old_out == fade:
            continue
        meta['FadeInTime'] = fade
        meta['FadeOutTime'] = fade
        rel = os.path.relpath(f, src_dir)
        out_path = os.path.join(dst_dir, rel)
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        with open(out_path, 'w', encoding='utf-8') as fp:
            json.dump(data, fp, ensure_ascii=False)
        changed.append((clip, old_in, fade))
    return changed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--name')
    ap.add_argument('--all', action='store_true')
    ap.add_argument('--out', help='输出目录（默认原地写 Output/Live2D）')
    ap.add_argument('--src',
                    help='读取目录（默认：给了 --out 就读 --out，否则读 Output/Live2D）。'
                         '跨目录变换必须显式指定，否则会读到另一批产物而空转')
    args = ap.parse_args()

    anim = json.load(open(ANIM_STATE, encoding='utf-8'))
    # ═══ 2026-12-04 修：`--out` 之前只改写入目录，**读的还是 LIVE2D_OUT** ═══
    # ## 症状
    # 用 `--out 临时目录` 做试管验证时，它读的是正式目录里的旧产物
    # （FadeInTime 已是 0.5）⇒ 判定"无需修改"⇒ 报「改 0 个」直接空转。
    # 实测：对刚由 extract_motions 生成的临时产物跑 `--out`，100% 假绿。
    # ## 修法
    # 显式 `--src` 指定读取目录；只给 `--out` 时按"in-place 语义"读同一目录
    # （原来的默认行为是读 LIVE2D_OUT，与 --out 组合时静默错配）。
    src = args.src or (args.out if args.out else LIVE2D_OUT)
    dst = args.out or LIVE2D_OUT
    if not os.path.isdir(src):
        ap.error(f'源目录不存在: {src}')
    if args.name:
        models = [args.name]
    elif args.all:
        models = [d for d in os.listdir(src) if os.path.isdir(os.path.join(src, d))]
    else:
        ap.error('必须给 --name 或 --all')

    total = 0
    for m in models:
        ch = apply_to_model(m, anim, src, dst)
        if ch is None:
            print(f'  -- {m}: 无 fades')
            continue
        total += len(ch)
        if args.name:
            for clip, old, new in ch:
                print(f'  {clip}: FadeInTime {old} → {new}')
        print(f'  {m}: 改 {len(ch)} 个 motion')
    print(f'\n总计改动 {total} 个 motion3.json → {dst}')


if __name__ == '__main__':
    main()

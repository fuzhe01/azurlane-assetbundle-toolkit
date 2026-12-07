#!/usr/bin/env python3
"""逐字段对比 SIREN 的 l2d.json 条目 vs 我们的 ship_l2d.json（同一皮肤）。

为什么需要（2026-12-07）：
用户要求「与 SIREN 逐模块详细对比，找出所有不同」。
按 id 对齐后能直接暴露：条目缺失、字段缺失、值不一致。

用法：
  py -3 scripts/diag/diff_l2d_vs_siren.py feiteliekaer_4
  py -3 scripts/diag/diff_l2d_vs_siren.py feiteliekaer_4 --field action_trigger
  py -3 scripts/diag/diff_l2d_vs_siren.py feiteliekaer_4 --id 40314327
"""
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
SIREN_MODELS = os.path.join(ROOT, '.diag', 'ref_siren', 'SIREN-main', 'models')
OURS = os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json')


def find_siren(painting):
    """按 painting 名在 SIREN models 下找 l2d.json"""
    for char in os.listdir(SIREN_MODELS):
        d = os.path.join(SIREN_MODELS, char)
        if not os.path.isdir(d):
            continue
        for skin in os.listdir(d):
            if skin == painting:
                f = os.path.join(d, skin, f'{painting}.l2d.json')
                if os.path.isfile(f):
                    return f
    return None


def load_json(p):
    return json.load(io.open(p, encoding='utf-8'))


def norm(v):
    """规范化以便比较：list/dict 排序后序列化，浮点保留 6 位"""
    if isinstance(v, float):
        return round(v, 6)
    if isinstance(v, list):
        return [norm(x) for x in v]
    if isinstance(v, dict):
        return {k: norm(v[k]) for k in sorted(v)}
    return v


def main():
    if len(sys.argv) < 2:
        print('用法: diff_l2d_vs_siren.py <painting> [--field X] [--id N]')
        return 2
    painting = sys.argv[1]
    only_field = None
    only_id = None
    if '--field' in sys.argv:
        only_field = sys.argv[sys.argv.index('--field') + 1]
    if '--id' in sys.argv:
        only_id = sys.argv[sys.argv.index('--id') + 1]

    sp = find_siren(painting)
    if not sp:
        print(f'[FAIL] SIREN 里找不到 {painting} 的 l2d.json')
        return 2
    sd = load_json(sp)
    siren_entries = {str(e.get('id')): e for e in sd.get('entries', [])}

    od = load_json(OURS)
    # 我们的表是所有皮肤混在一起的扁平表，用与 SIREN 相同的 id 取
    ours = {k: v for k, v in od.items() if k in siren_entries}

    print(f'SIREN: {sp}')
    print(f'  条目 {len(siren_entries)}')
    print(f'我们: {OURS}')
    print(f'  按 SIREN id 命中 {len(ours)}')
    print()

    # 元信息
    print('=== 元信息 ===')
    print(f"  skin_id    SIREN={sd.get('skin_id')}")
    print(f"  name       SIREN={sd.get('name')}")
    print(f"  ship_group SIREN={sd.get('ship_group')}")
    lo = sd.get('live2d_offset')
    print(f"  live2d_offset SIREN={lo}")
    print(f"  mainui_shift  SIREN={json.dumps(sd.get('mainui_shift'), ensure_ascii=False)[:200]}")
    print(f"  idle_index    SIREN={sd.get('idle_index')}")
    print()

    # 缺失条目
    missing = sorted(set(siren_entries) - set(ours))
    extra = sorted(set(ours) - set(siren_entries))
    if missing:
        print(f'🔴 SIREN 有、我们缺: {len(missing)} 条')
        for k in missing:
            e = siren_entries[k]
            print(f"   {k}  {e.get('draw_able_name'):18s} mode={e.get('mode')} "
                  f"param={str(e.get('parameter'))[:20]:20s} type={_type_of(e)}")
        print()
    if extra:
        print(f'ℹ️ 我们有、SIREN 没有: {len(extra)} 条  {extra[:10]}')
        print()

    # 字段级对比
    fields = set()
    for v in siren_entries.values():
        fields |= set(v.keys())
    for v in ours.values():
        fields |= set(v.keys())
    fields.discard('key')   # SIREN 内部用

    diffs = {}
    for eid in sorted(set(siren_entries) & set(ours)):
        if only_id and eid != only_id:
            continue
        se, oe = siren_entries[eid], ours[eid]
        for f in sorted(fields):
            if only_field and f != only_field:
                continue
            sv, ov = norm(se.get(f)), norm(oe.get(f))
            if sv != ov:
                diffs.setdefault(f, []).append((eid, sv, ov))

    if diffs:
        print(f'🔴 字段值不一致: {sum(len(v) for v in diffs.values())} 处，涉及 {len(diffs)} 个字段')
        for f in sorted(diffs, key=lambda k: -len(diffs[k])):
            rows = diffs[f]
            print(f'\n  ── {f}  ({len(rows)} 条不同)')
            for eid, sv, ov in rows[:6]:
                name = siren_entries[eid].get('draw_able_name', '')
                print(f'     {eid} {name:16s} SIREN={json.dumps(sv, ensure_ascii=False)[:70]}')
                print(f'     {"":16s} {"":16s} 我们 ={json.dumps(ov, ensure_ascii=False)[:70]}')
            if len(rows) > 6:
                print(f'     … 还有 {len(rows)-6} 条')
    else:
        print('✅ 共同条目字段全部一致')
    return 0


def _type_of(e):
    at = e.get('action_trigger')
    if isinstance(at, dict):
        return at.get('type')
    return None


if __name__ == '__main__':
    sys.exit(main())
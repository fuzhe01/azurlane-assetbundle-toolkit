#!/usr/bin/env python3
"""从**真源**生成换装参数表（costume_params.json）。

## 为什么重写（2026-11-03）

旧版 `export_costume_params.py` 靠「值域扫描 + 名称语义命中 + drawable 映射」推断，
产物 `costume_params.json` 在盘上**根本不存在** ⇒ 前端「换装」区永远是空的。
（用户报告：换装参数没生效入口、需要在特定动作页点击才行。）

真源其实一直都在：`ship_l2d.json` 的 `parameter` 字段就是**游戏里可被互动区驱动的参数**，
经 `build_ship_l2d_map.py` 导出为 `ship_l2d_map.json` 的 `kind=='circle'`（点按切档）
与 `kind=='drag'`（拖动调值）条目。它自带：
  · `param`     参数名
  · `draw`      驱动它的判定区名（可反查语义）
  · `range`     值域（真源给出，不用扫）
  · `smooth`    过渡时长（默认 100ms）
  · `target`    档位目标值（点按时的目标）

⇒ 本脚本只做**转格式**，不做任何推断。

## 判据（可证伪）

  · 条目的 `param` 必须在该模型 motion3 的曲线里出现过——否则它不驱动任何可见件，
    放进面板只会得到「拖了没反应」（用户明确要求：**无效的选项要去掉**）。
  · 排除逐帧驱动参数（眨眼/视线/呼吸/角度）：它们由运行时和鼠标控制，
    面板钉住会破坏表现。

输出 `Output/gallery_v2/costume_params.json`：
    { 模型key: [ {id, label, kind, lo, hi, def, draw, smooth, target}, ... ] }
"""
import os
import sys
import json
import glob
import argparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths as P

sys.stdout.reconfigure(encoding='utf-8')

MAP_PATH = os.path.join(P.OUT, 'gallery_v2', 'ship_l2d_map.json')
META_PATH = os.path.join(P.OUT, 'gallery_v2', 'l2d_runtime_meta.json')
DST = os.path.join(P.OUT, 'gallery_v2', 'costume_params.json')

# 逐帧驱动参数：不进换装面板（钉住会破坏眨眼/呼吸/视线跟随）
EXCLUDE_RE = (
    'eyeball', 'eyeopen', 'eyelopen', 'eyeropen', 'breath', 'angle',
    'bodyangle', 'cheek', 'brow', 'mouthform', 'eyeform', 'paramangle',
)

# 官方中文名里的占位串（实测存在），不当缺失、也不当可读标签
PLACEHOLDER_NAMES = {'=====', '====', '----', '---', '===', '=', '-', ''}


def load_display_names():
    """模型 → {参数ID: 官方中文名}。缺文件时返回空 dict（不硬失败）。"""
    if not os.path.isfile(META_PATH):
        return {}
    try:
        meta = json.load(open(META_PATH, encoding='utf-8'))
    except Exception:
        return {}
    out = {}
    for k, v in meta.items():
        pn = v.get('params') or {}
        if pn:
            out[k.lower()] = pn
    return out


def pick_label(param, cnmap):
    """优先官方中文名，其次内部 ID。占位名回落 ID。"""
    nm = (cnmap or {}).get(param)
    if nm and nm.strip() not in PLACEHOLDER_NAMES:
        return nm.strip()
    return param


def curve_params(model_key):
    """该模型 motion3 里出现过的全部参数名（= 会驱动可见件的参数）。"""
    out = set()
    mdir = os.path.join(P.OUT, 'Live2D', model_key, 'motion')
    if not os.path.isdir(mdir):
        return out
    for f in glob.glob(os.path.join(mdir, '*.motion3.json')):
        if 'bak' in os.path.basename(f):
            continue
        try:
            d = json.load(open(f, encoding='utf-8'))
        except Exception:
            continue
        for c in d.get('Curves', []):
            cid = str(c.get('Id') or '').replace('Parameters/', '')
            if cid:
                out.add(cid)
    return out


def build():
    smap = json.load(open(MAP_PATH, encoding='utf-8'))
    disp = load_display_names()
    result = {}
    stats = {'total': 0, 'kept': 0, 'no_curve': 0, 'excluded': 0,
             'cn': 0, 'no_cn': 0}

    for key, rows in sorted(smap.items()):
        have = curve_params(key)
        cnmap = disp.get(key.lower()) or {}
        out = []
        seen = set()
        for e in rows:
            p = e.get('param')
            if not p or p in seen:
                continue
            if e['kind'] not in ('circle', 'drag'):
                continue
            stats['total'] += 1
            low = p.lower()
            if any(x in low for x in EXCLUDE_RE):
                stats['excluded'] += 1
                continue
            if have and p not in have:
                stats['no_curve'] += 1
                continue
            rng = e.get('range')
            if not (isinstance(rng, list) and len(rng) == 2):
                rng = [0, 1]
            label = pick_label(p, cnmap)
            if label != p:
                stats['cn'] += 1
            else:
                stats['no_cn'] += 1
            out.append({
                'id': p,
                'label': label,
                'kind': 'switch' if e['kind'] == 'circle' else 'slider',
                'lo': rng[0],
                'hi': rng[1],
                'def': rng[0],
                'draw': e.get('draw'),
                'smooth': e.get('smooth'),
                'target': e.get('target'),
            })
            seen.add(p)
            stats['kept'] += 1
        if out:
            result[key] = out

    return result, stats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    args = ap.parse_args()

    if not os.path.isfile(MAP_PATH):
        sys.exit(f'缺 {MAP_PATH}：先跑 scripts/build_ship_l2d_map.py')

    data, stats = build()
    print('模型 %d 个 / 条目 %d' % (len(data), stats['kept']))
    print('  候选 %d → 保留 %d（排除逐帧 %d / 无曲线 %d）'
          % (stats['total'], stats['kept'], stats['excluded'], stats['no_curve']))
    print('  官方中文名 %d 条 / 回落内部ID %d 条' % (stats['cn'], stats['no_cn']))
    # 展示带中文名的样例（用户可直接核对用词是否与游戏一致）
    shown = 0
    for k in sorted(data):
        cn = [x for x in data[k] if x['label'] != x['id']]
        if cn and shown < 6:
            print('  %-20s %s' % (k, ', '.join('%s=%s' % (x['id'], x['label']) for x in cn[:3])[:90]))
            shown += 1

    if args.check:
        print('（--check，未写盘）')
        return 0

    os.makedirs(os.path.dirname(DST), exist_ok=True)
    with open(DST, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, separators=(',', ':'))
    print('\n产物: %s (%.1f KB)' % (DST, os.path.getsize(DST) / 1024))
    return 0


if __name__ == '__main__':
    sys.exit(main())

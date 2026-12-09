#!/usr/bin/env python3
"""report_l2d_gaps.py — 输出 Live2D 还原缺口全景报告。

## 输出
docs/L2D_GAP_REPORT.md

## ⚠️ 只统计**画廊实际保留**的模型
用户 2026-12-09 明确：
> 「`_hx` 变体是国服特有的，我们的画廊已经过滤了和谐变体，保留的是未和谐圆体」

⇒ `_hx` 模型的 motion 缺失是**正常现象**（它们本就不该出现在画廊），
   统计时必须按 `index.json` 里 `skin.live2d` 为真的模型取交集，
   否则会把 49 个模型/3496 条缺失误报成缺口（实际是 23 个/782 条）。

## 三类缺口
① motion 缺失（真源引用动作，产物没 .motion3.json）
② 行为无落点（闸 1）
③ 语义不自洽（闸 2）

## 用法
py -3 scripts/diag/report_l2d_gaps.py
"""
import io
import json
import os
import sys
from collections import defaultdict

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

ROOT = r'D:\azurlane-assetbundle-toolkit'
BEH = os.path.join(ROOT, 'Output', 'gallery_v2', 'l2d_behavior')
L2D = os.path.join(ROOT, 'Output', 'Live2D')
IDX = os.path.join(ROOT, 'Output', 'gallery_v2', 'index.json')
OUT = os.path.join(ROOT, 'docs', 'L2D_GAP_REPORT.md')


def gallery_live2d_models():
    """画廊实际保留的 live2d 模型（已排除 _hx 和谐变体）。"""
    if not os.path.isfile(IDX):
        return None
    idx = json.load(io.open(IDX, encoding='utf-8'))
    return {sk['key'] for s in idx.get('ships') or []
            for sk in (s.get('skins') or []) if sk.get('live2d')}


def main():
    keep = gallery_live2d_models()
    rows = []
    for f in sorted(os.listdir(BEH)):
        if not f.endswith('.json'):
            continue
        m = f[:-5]
        if keep is not None and m not in keep:
            continue                    # 非画廊模型（含 _hx）不计
        try:
            d = json.load(io.open(os.path.join(BEH, f), encoding='utf-8'))
        except Exception:
            continue
        mdir = os.path.join(L2D, m, 'motion')
        groups = set()
        if os.path.isdir(mdir):
            groups = {x[:-len('.motion3.json')] for x in os.listdir(mdir)
                      if x.endswith('.motion3.json')}
        miss = defaultdict(int)
        total_refs = 0
        for z, zz in (d.get('zones') or {}).items():
            for eff in zz.get('effects') or []:
                if eff.get('kind') != 'play_motion':
                    continue
                total_refs += 1
                g = eff.get('group')
                if not g or g in groups:
                    continue
                if g.startswith('main_') and 'main_3' in groups:
                    continue
                miss[g] += 1
        rows.append({
            'model': m,
            'motionCount': len(groups),
            'zoneCount': (d.get('counts') or {}).get('zones', 0),
            'spCount': (d.get('counts') or {}).get('stateParams', 0),
            'totalRefs': total_refs,
            'missCount': sum(miss.values()),
            'missGroups': sorted(miss),
        })

    total = len(rows)
    bad = [r for r in rows if r['missCount']]
    total_miss = sum(r['missCount'] for r in rows)
    total_refs = sum(r['totalRefs'] for r in rows)
    clean = total - len(bad)

    lines = []
    A = lines.append
    A('# Live2D 还原缺口全景报告')
    A('')
    A('> 由 `scripts/diag/report_l2d_gaps.py` 自动生成（只统计画廊实际保留的模型）。')
    A('> 数据源：`Output/gallery_v2/l2d_behavior/*.json` × `Output/Live2D/<model>/motion/`')
    A('> 画廊模型集：`Output/gallery_v2/index.json` 里 `skin.live2d` 为真的皮肤。')
    A('')
    A('## 汇总')
    A('')
    A('| 指标 | 数值 |')
    A('|---|---|')
    A('| 画廊里 Live2D 模型数 | %d |' % total)
    A('| 真源动作引用总数 | %d |' % total_refs)
    A('| **缺失的 motion 引用** | **%d** |' % total_miss)
    A('| 受影响模型数 | %d (%.1f%%) |' % (len(bad), len(bad) / max(1, total) * 100))
    A('| 完全对齐的模型 | %d (%.1f%%) |' % (clean, clean / max(1, total) * 100))
    A('')
    A('## 已排除的误报')
    A('')
    A('**`_hx` 变体不参与统计。** 用户 2026-12-09 明确：')
    A('> `_hx` 变体是国服特有的，画廊已经过滤了和谐变体，保留的是未和谐原体。')
    A('')
    A('按全量 162 个 l2d_behavior 文件统计会得到 49 个模型 / 3496 条缺失，')
    A('其中 26 个模型 / 2714 条是 `_hx` 变体 —— 这些本就不该出现在画廊，属正常。')
    A('')
    A('## 结论')
    A('')
    A('**这 %d 条缺失全部是「真源说点了会播这个动作，但产物里没有这个动作文件」。**' % total_miss)
    A('')
    A('表现：用户点这些互动区**完全没有反应，也没有任何报错**。')
    A('')
    A('这不是行为生成器的问题，是**上游 motion 导出缺失**。')
    A('逐个手改页面逻辑永远修不到这里 —— 因为页面在找不到动作组时会静默 `return false`。')
    A('')
    A('## 受影响模型（按缺失数排序）')
    A('')
    A('| 模型 | 真源引用 | 实际 motion | 缺失 | 有行为的区 | stateParams |')
    A('|---|---|---|---|---|---|')
    for r in sorted(bad, key=lambda x: -x['missCount']):
        A('| `%s` | %d | %d | **%d** | %d | %d |'
          % (r['model'], r['totalRefs'], r['motionCount'], r['missCount'],
             r['zoneCount'], r['spCount']))
    A('')
    A('## 缺失的动作组明细')
    A('')
    for r in sorted(bad, key=lambda x: -x['missCount']):
        A('### `%s`（缺 %d）' % (r['model'], r['missCount']))
        A('')
        A('```')
        A(', '.join(r['missGroups']))
        A('```')
        A('')
    A('## 下一步')
    A('')
    A('1. **优先补这 %d 个模型的 motion 导出**：动作在 AssetBundle 里应该存在，只是没被导出。' % len(bad))
    A('2. 补完后重跑：')
    A('   ```')
    A('   py -3 scripts/build_l2d_behavior.py --all --apply')
    A('   py -3 scripts/validate_l2d_behavior.py --all')
    A('   ```')
    A('   闸 2 的不合格数应从 %d 降到 0。' % len(bad))
    A('3. 若某动作在资源里确实不存在（真源数据陈旧），在 `l2d_behavior` 里标记')
    A('   `missingInAsset: true`，页面据此**禁用该区**（不静默无反应）。')

    io.open(OUT, 'w', encoding='utf-8', newline='\n').write('\n'.join(lines) + '\n')
    print('已生成: %s' % OUT)
    print()
    print('画廊模型 %d / 引用 %d / 缺失 %d / 受影响 %d (%.1f%%) / 完全对齐 %d'
          % (total, total_refs, total_miss, len(bad),
             len(bad) / max(1, total) * 100, clean))


if __name__ == '__main__':
    main()
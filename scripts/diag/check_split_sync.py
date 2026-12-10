"""检查分片目录与整文件是否一致（审核员 audit-carry-split 的 C 项）。

## 为什么需要
```
管线外还有 4 个写入点能破坏一致性（都不在 STEPS 里）：
  build_state_set_from_interaction.py:43/83
  build_talisman_state.py:120/155
  patch_action_state_pins.py:99/130
  infer_state_params.py:255

它们都是 load → 改 → 整文件写回
⇒ 任何人手工跑一次并带 --write/--apply，整文件就更新了
⇒ 而 motion_chain/ 分片保持旧值
⇒ 前端优先读分片 ⇒ 页面看到旧数据，且会持续存在

目前 verify_pipeline_sync 只报「部分在管道/孤儿写入者」，
**没有任何检查能发现分片与整文件不一致**。
```

## 判据
```
对被拆的 5 个配置，逐模型比对：
  sha256(json.dumps(models[m], sort_keys, separators))  vs  sha256(分片文件内容)
不一致即红（非零退出）。
```

## 用法
```
py -3 scripts/diag/check_split_sync.py           # 全部 5 个
py -3 scripts/diag/check_split_sync.py --only motion_chain
```
"""
import argparse
import hashlib
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ROOT = r'D:\azurlane-assetbundle-toolkit'
GALLERY = os.path.join(ROOT, 'Output', 'gallery_v2')

# 与 split_big_configs.py 的 TARGETS 保持一致
TARGETS = [
    ('curve_nature.json', True),
    ('motion_curve_sets.json', False),
    ('param_drawables.json', False),
    ('moc3_param_ranges.json', False),
    ('motion_chain.json', True),
]

ap = argparse.ArgumentParser()
ap.add_argument('--only', default=None, help='只查一个（去掉 .json）')
ap.add_argument('--limit', type=int, default=0, help='每个配置最多报几条不一致')
a = ap.parse_args()


def canon(obj):
    """与 split_big_configs.py 写盘时**相同**的序列化方式。"""
    return json.dumps(obj, ensure_ascii=False, separators=(',', ':'))


total_bad = 0
total_checked = 0
problems = []

for name, two_layer in TARGETS:
    stem = name[:-5]
    if a.only and a.only != stem:
        continue

    src = os.path.join(GALLERY, name)
    split_dir = os.path.join(GALLERY, stem)
    idx_p = os.path.join(split_dir, '_index.json')

    if not os.path.isfile(src):
        problems.append((stem, 'MISSING_SRC', src))
        continue
    if not os.path.isfile(idx_p):
        problems.append((stem, 'MISSING_SPLIT', split_dir))
        continue

    full = json.load(io.open(src, encoding='utf-8'))
    idx = json.load(io.open(idx_p, encoding='utf-8'))

    if idx.get('split') is not True:
        problems.append((stem, 'NOT_SPLIT', idx.get('split')))
        continue

    models = full.get('models') if two_layer else full
    if not isinstance(models, dict):
        problems.append((stem, 'NO_MODELS', type(models).__name__))
        continue

    idx_models = set(str(x) for x in (idx.get('models') or []))
    full_models = set(str(x) for x in models.keys())

    only_full = full_models - idx_models
    only_idx = idx_models - full_models
    if only_full:
        problems.append((stem, 'INDEX_MISSING_%d' % len(only_full),
                         sorted(only_full)[:5]))
        total_bad += len(only_full)
    if only_idx:
        problems.append((stem, 'INDEX_EXTRA_%d' % len(only_idx),
                         sorted(only_idx)[:5]))
        total_bad += len(only_idx)

    # 逐模型比内容
    bad = []
    for m in sorted(full_models & idx_models):
        safe = ''.join(c for c in str(m) if c.isalnum() or c in '_-')
        if not safe:
            continue
        p = os.path.join(split_dir, safe + '.json')
        if not os.path.isfile(p):
            bad.append((m, 'SHARD_MISSING'))
            continue
        want = canon(models[m])
        got = io.open(p, encoding='utf-8').read()
        total_checked += 1
        if want != got:
            hw = hashlib.sha256(want.encode('utf-8')).hexdigest()[:12]
            hg = hashlib.sha256(got.encode('utf-8')).hexdigest()[:12]
            bad.append((m, 'DIFF %s vs %s (len %d vs %d)'
                        % (hw, hg, len(want), len(got))))

    if bad:
        total_bad += len(bad)
        lim = a.limit if a.limit else len(bad)
        problems.append((stem, 'CONTENT_DIFF_%d' % len(bad), bad[:lim]))

    print('  %-26s 模型 %4d  比对 %4d  不一致 %d'
          % (stem, len(full_models), len(full_models & idx_models), len(bad)))

print()
print('=' * 76)
if problems:
    for stem, kind, detail in problems:
        print('❌ %-22s %s' % (stem, kind))
        if isinstance(detail, list):
            for it in detail[:10]:
                print('      %s' % (it,))
        else:
            print('      %s' % (detail,))
    print()
    print('汇总：比对 %d 个模型，不一致 %d 处' % (total_checked, total_bad))
    print('结论：分片与整文件**不同步** ⇒ 前端读到的可能是旧数据')
    print('修复：py -3 scripts/split_big_configs.py --apply')
    print('=' * 76)
    sys.exit(1)
else:
    print('✅ 全部分片与整文件一致（比对 %d 个模型）' % total_checked)
    print('=' * 76)
    sys.exit(0)
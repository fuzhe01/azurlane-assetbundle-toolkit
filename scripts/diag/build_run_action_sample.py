#!/usr/bin/env python3
"""S872 构造 `run_action` recorder 的专项验证样本（含全部短动作）。

## 为什么必须单独构造
```
80 条子集（spec_was_ku80.json）**只有 state_set 类型**，一条 action_trigger 都没有
⇒ 拿它验 run_action 等于没验
而 strat400 里 action_trigger 有 218 条，全跑要约 1 小时
```

## 抽样策略（不是随机）
```
审核报告 11 实测：218 条 action_trigger 里 **43 条动作时长 < 2.0s**
  最短 gaoxiong_7/touch_idle3 = 0.68s
⇒ 旧判据（wait_until 轮询 2.0s）在这 43 条上必然假红
⇒ 验证 recorder 有没有效，**必须优先覆盖这些**
```
本脚本：
  ① 扫所有 motion3.json 拿时长（离线，零浏览器）
  ② 取 **全部 < 2.0s 的条目**（若超过 30 条则按模型轮转取 30）
  ③ 再补 ~10 条 >= 2.0s 的作对照（证明没把长动作弄坏）
  ④ 合计约 40 条

## 判据
```
· 短动作（<2.0s）的 PASS 率必须显著高于旧判据（旧判据在这批上应大量假红）
· 长动作（>=2.0s）不得出现 FAIL（回归证明）
· 若某条 FAIL，其 why 里应能看出是真没播还是门控拦掉，不是"currentGroup ∉ 期望"
```

用法：py -3 scripts/diag/build_run_action_sample.py
"""
import json
import os
import sys
from collections import Counter, defaultdict

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.abspath(os.path.join(_HERE, '..', '..'))
sys.stdout.reconfigure(encoding='utf-8')

STRAT = os.path.join(_ROOT, '.diag', 'spec_strat400.json')
OUT = os.path.join(_ROOT, '.diag', 'spec_runaction40.json')
L2D = os.path.join(_ROOT, 'Output', 'Live2D')


def dur_of(model, group):
    p = os.path.join(L2D, model, 'motion', group + '.motion3.json')
    if not os.path.isfile(p):
        return None
    try:
        d = json.load(open(p, encoding='utf-8'))
        v = (d.get('Meta') or {}).get('Duration')
        return float(v) if v is not None else None
    except Exception:  # noqa: BLE001
        return None


def main():
    doc = json.load(open(STRAT, encoding='utf-8'))
    at = [s for s in doc['specs'] if s['type'] == 'action_trigger']
    print('strat400 里 action_trigger: %d 条' % len(at))

    # 每条取「期望动作组的最短时长」（期望可能有多个组）
    rows = []
    for s in at:
        exp = (s.get('expect') or {}).get('currentGroup_in') or []
        model = str(s.get('model') or '')
        ds = [(g, dur_of(model, g)) for g in exp]
        ds = [(g, d) for g, d in ds if d is not None]
        if not ds:
            rows.append((s, None, None))
            continue
        g, d = min(ds, key=lambda x: x[1])
        rows.append((s, d, g))

    known = [(s, d, g) for s, d, g in rows if d is not None]
    unknown = [s for s, d, g in rows if d is None]
    print('有时长: %d  缺文件/无时长: %d' % (len(known), len(unknown)))

    buckets = Counter()
    for s, d, g in known:
        if d < 1.0:
            buckets['<1.0'] += 1
        elif d < 1.5:
            buckets['1.0-1.5'] += 1
        elif d < 2.0:
            buckets['1.5-2.0'] += 1
        else:
            buckets['>=2.0'] += 1
    print('时长分布: %s' % json.dumps(buckets, ensure_ascii=False))

    short = sorted([x for x in known if x[1] < 2.0], key=lambda x: x[1])
    long_ = sorted([x for x in known if x[1] >= 2.0], key=lambda x: x[1])
    print('短动作(<2.0s): %d  长动作(>=2.0s): %d' % (len(short), len(long_)))

    # 短动作按模型轮转取最多 30
    def round_robin(items, cap):
        bym = defaultdict(list)
        for it in items:
            bym[str(it[0].get('model') or '')].append(it)
        order = sorted(bym)
        idx = {m: 0 for m in order}
        out = []
        while len(out) < cap:
            prog = False
            for m in order:
                if len(out) >= cap:
                    break
                if idx[m] < len(bym[m]):
                    out.append(bym[m][idx[m]])
                    idx[m] += 1
                    prog = True
            if not prog:
                break
        return out

    pick_short = round_robin(short, 30)
    pick_long = round_robin(long_, 10)
    picked = [(s, d, g, 'SHORT' if d < 2.0 else 'LONG') for s, d, g in pick_short + pick_long]

    print('\n抽中 %d 条（SHORT %d / LONG %d），覆盖 %d 个模型'
          % (len(picked), len(pick_short), len(pick_long),
             len(set(str(s.get('model')) for s, _, _, _ in picked))))
    print('\n%-20s %-16s %-8s %s' % ('model', 'click_area', 'dur', '期望组'))
    for s, d, g, tag in picked:
        print('  %-18s %-16s %-8.2f %s  [%s]'
              % (s.get('model'), (s.get('input') or {}).get('click_area'),
                 d, g, tag))

    out = {
        'meta': {
            'source': STRAT,
            'built_by': 'build_run_action_sample.py (S872)',
            'purpose': 'run_action recorder 专项验证：优先覆盖全部短动作',
            'total': len(picked),
            'n_short': len(pick_short), 'n_long': len(pick_long),
            'short_all_in_pool': len(short),
            'note': ('旧判据 wait_until(timeout=2.0) 在 <2.0s 动作上必然假红；'
                     '本样本用来证明 recorder 修好了这类，且没弄坏长动作'),
        },
        'specs': [s for s, _, _, _ in picked],
    }
    json.dump(out, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False)
    print('\n产物: %s (%.1f KB)' % (OUT, os.path.getsize(OUT) / 1024))
    return 0


if __name__ == '__main__':
    sys.exit(main())

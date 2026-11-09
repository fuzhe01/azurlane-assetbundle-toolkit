#!/usr/bin/env python3
"""S820 只跑那 80 条 `known_unimplemented` 的 state_set（change 通道修复后的真实验收）。

## 为什么单独跑
```
`behavior_spec_multi.json` 2410 条里，**80 条**标了 known_unimplemented
理由统一是：「listener_data.change 通道当前不生效（execL 缺陷）」
⇒ 本轮 S810-S815 修好了四层缺陷 ⇒ **这 80 条必须重新验收**
⇒ 但它们被标了 unimpl ⇒ 原 eval 会把它们排除在分母外
⇒ 本脚本做法：**复制一份去掉 unimpl 标记的临时 spec**，只留这 80 条，跑完看真实结果
```

## 判据
```
① 通过率 = PASS / (PASS+FAIL)，不含 CONFOUNDED/ERROR（与原口径一致）
② 若某条 FAIL ⇒ 那是**独立的真缺陷**（不是"通道未实现"）⇒ 应标 REAL_DEFECT
③ 必须打印：spec 文件 / 总条数 / 跑了多少 / 全库总行数（防"样本当全库"）
```
"""
import json
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
SPEC = os.path.join(ROOT, 'docs', 'spec', 'behavior_spec_multi.json')
TMP = os.path.join(ROOT, '.diag', 'spec_unimpl80.json')
MAP = os.path.join(ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json')


def main():
    d = json.load(open(SPEC, encoding='utf-8'))
    specs = d if isinstance(d, list) else (d.get('specs') or d.get('items') or [])
    print('源 spec: %s' % os.path.basename(SPEC))
    print('  总条数: %d' % len(specs))

    ki = [s for s in specs if isinstance(s, dict) and s.get('known_unimplemented')]
    print('  known_unimplemented: **%d** 条（全部 state_set）' % len(ki))

    # 全库行数（防样本当全库）
    mp = json.load(open(MAP, encoding='utf-8'))
    tot_rows = sum(len(v or []) for v in mp.values())
    print('  全库总行数: %d（111 模型）' % tot_rows)

    # 写临时 spec：只留这 80 条，**去掉 unimpl 标记**
    out = []
    for s in ki:
        t = dict(s)
        t.pop('known_unimplemented', None)
        t.pop('unimpl_reason', None)
        # 标记来源便于追溯
        t['_s820_from_unimpl'] = True
        out.append(t)

    payload = {'specs': out, '_note': 'S820 临时：80 条原 known_unimplemented，已去标记'}
    os.makedirs(os.path.dirname(TMP), exist_ok=True)
    json.dump(payload, open(TMP, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('  临时 spec: %s（%d 条，已去 unimpl 标记）'
          % (os.path.basename(TMP), len(out)))

    print('')
    print('=' * 92)
    print('跑这 %d 条（--spec 指向临时文件 --limit 0）' % len(out))
    print('=' * 92)

    r = subprocess.run(
        [sys.executable, 'scripts/diag/eval_behavior_spec.py',
         '--spec', TMP, '--limit', '0'],
        cwd=ROOT, capture_output=True, text=True, encoding='utf-8',
        errors='replace')
    t = r.stdout or ''
    print(t[-4000:] if len(t) > 4000 else t)
    if r.returncode not in (0,):
        print('[eval rc=%s]' % r.returncode)
        if r.stderr:
            print(r.stderr[-600:])
    return 0


if __name__ == '__main__':
    sys.exit(main())
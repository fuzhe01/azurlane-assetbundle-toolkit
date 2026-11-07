#!/usr/bin/env python3
"""S673 数据侧核查（审核 P1/P2）：
  ① smooth / smoothRevert / parameterSmoothTime 的覆盖率（平滑层前置判据）
  ② 真源 assistantTouchParts 是否真是 head/body/special 三区（别只信产品注释）
"""
import collections
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
RAW = os.path.join(ROOT, 'inputs', 'azdata', 'ship_l2d.json')
SRC = os.path.join(ROOT, 'gallery_src', 'index.html')


def part_smooth():
    raw = json.load(open(RAW, encoding='utf-8'))
    rows = [v for v in raw.values() if isinstance(v, dict)]
    n = len(rows)
    print('=' * 92)
    print('S673-① 平滑层字段覆盖率（审核 P1 前置判据）')
    print('=' * 92)
    print('  真源行总数: %d' % n)
    for f in ('smooth', 'smooth_revert', 'smoothRevert', 'smooth_time',
              'smoothTime', 'parameterSmoothTime', 'parameter_smooth_time',
              'revert', 'range_abs', 'ignore_action'):
        c = sum(1 for v in rows if v.get(f) is not None)
        pct = 100.0 * c / max(1, n)
        flag = ''
        if f in ('smooth', 'smooth_revert', 'smooth_time'):
            flag = ' ← 平滑层需要' if pct < 90 else ' ← 平滑层需要 ✅≥90%'
        print('  %-22s %5d / %d = %5.1f%%%s' % (f, c, n, pct, flag))
    # 也看所有 key 里含 smooth 的
    ks = collections.Counter()
    for v in rows:
        for k in v:
            if 'smooth' in str(k).lower():
                ks[k] += 1
    print('')
    print('  含 "smooth" 的字段: %s' % (dict(ks) if ks else '⟨无⟩'))
    return 0


def part_assist():
    raw = json.load(open(RAW, encoding='utf-8'))
    print('')
    print('=' * 92)
    print('S673-② 真源里 head/body/special 三区的依据（审核 P2）')
    print('=' * 92)
    # 1) ship_l2d 里有没有 TouchHead/Body/Special 行
    hits = []
    for k, v in raw.items():
        if not isinstance(v, dict):
            continue
        d = str(v.get('draw_able_name') or '')
        if d.lower() in ('touchhead', 'touchbody', 'touchspecial'):
            hits.append((k, str(v.get('ship_skin_id')), d,
                         v.get('action_trigger'), v.get('parameter')))
    print('  ship_l2d 里 TouchHead/Body/Special 行数: %d' % len(hits))
    for h in hits[:8]:
        print('    row=%-10s skin=%-8s draw=%-14r at=%s param=%r'
              % (h[0], h[1], h[2],
                 json.dumps(h[3], ensure_ascii=False)[:50], h[4]))
    print('')

    # 2) 产品里 assistantTouchParts 的引用
    src = io.open(SRC, encoding='utf-8', errors='ignore').read()
    print('  产品里 "assistantTouchParts" 出现次数: %d'
          % src.count('assistantTouchParts'))
    lines = src.split('\n')
    for i, l in enumerate(lines):
        if 'assistantTouchParts' in l:
            print('    L%-6d %s' % (i + 1, l.strip()[:100]))
    print('')

    # 3) 真源 lua 文件里找（若解包目录在）
    lua_dirs = [os.path.join(ROOT, 'inputs'), os.path.join(ROOT, 'files')]
    found = []
    for d in lua_dirs:
        for root, _, files in os.walk(d):
            for f in files:
                if f.endswith('.lua') and 'live2d' in f.lower():
                    found.append(os.path.join(root, f))
        if len(found) > 40:
            break
    print('  本地 live2d*.lua 文件数: %d' % len(found))
    for p in found[:6]:
        print('    %s' % p.replace(ROOT + os.sep, ''))
    if found:
        # 在 lua 里搜 assistantTouchParts
        n_hit = 0
        for p in found:
            try:
                txt = io.open(p, encoding='utf-8', errors='ignore').read()
            except Exception:
                continue
            if 'assistantTouchParts' in txt:
                n_hit += 1
                for i, l in enumerate(txt.split('\n')):
                    if 'assistantTouchParts' in l:
                        print('    %s:L%d  %s'
                              % (os.path.basename(p), i + 1, l.strip()[:90]))
        print('  含 assistantTouchParts 的 lua 文件数: %d' % n_hit)
    else:
        print('  ⚠️ 本地没有解包的 live2d lua ⇒ 无法直接核实真源（需解包或查已有取证）')
    return 0


def main():
    part_smooth()
    part_assist()
    return 0


if __name__ == '__main__':
    sys.exit(main())
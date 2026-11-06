#!/usr/bin/env python3
"""`changeIdleIndex` 现在是**真实实现**（不只是解析），把它从 todo 恢复为 port。"""
import json
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
NM = ROOT + r'\docs\spec\l2d_name_map.json'
JS = ROOT + r'\gallery_src\index.html'


def strip_comments(t):
    out = []
    i, n, q = 0, len(t), None
    while i < n:
        c = t[i]
        if q:
            out.append(c)
            if c == '\\' and i + 1 < n:
                out.append(t[i + 1])
                i += 2
                continue
            if c == q:
                q = None
            i += 1
            continue
        if c in ('"', "'", '`'):
            q = c
            out.append(c)
            i += 1
            continue
        if c == '/' and i + 1 < n and t[i + 1] == '*':
            j = t.find('*/', i + 2)
            if j < 0:
                break
            out.append('\n' * t.count('\n', i, j))
            i = j + 2
            continue
        if c == '/' and i + 1 < n and t[i + 1] == '/':
            j = t.find('\n', i)
            if j < 0:
                break
            i = j
            continue
        out.append(c)
        i += 1
    return ''.join(out)


code = strip_comments(open(JS, encoding='utf-8').read())

# 本轮真正实现了：changeIdleIndex 的两处必补语义（idle_change 布尔 + ON_ACTION_CHANGE_IDLE 触发）
UPGRADE = {
    'changeIdleIndex': ('__l2IdleChange',
                        '本轮实现：切待机组时算出 idle_change 并触发 type=3 的 state_sets'
                        '（真源 `live2d.lua:1206-1224`），开放 `__l2IdleChange` 快照'),
    'changeActionIdle': ('__l2IdleChange',
                         '同上（真源这个别名与 changeIdleIndex 共用同一语义）'),
}

data = json.load(open(NM, encoding='utf-8'))
for k, (impl, why) in UPGRADE.items():
    n = len(re.findall(r'(?<![A-Za-z0-9_])' + re.escape(impl) + r'(?![A-Za-z0-9_])', code))
    if n == 0:
        print(f'  ✗ {k}: 标识符 {impl} 不存在，跳过')
        continue
    data[k] = {'impl': impl, 'why': why, 'verified': True, 'hits': n}
    print(f'  ✅ {k} → {impl} (hits {n})')

with open(NM, 'w', encoding='utf-8') as f:
    json.dump(data, f, ensure_ascii=False, indent=1)
print(f'\n映射表总条数: {len(data)}')

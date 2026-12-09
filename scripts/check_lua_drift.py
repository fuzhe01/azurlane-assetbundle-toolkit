#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""check_lua_drift.py — 真源 lua 漂移检测。

## 为什么需要

```
docs/LIVE2D_MECHANISM_SPEC.md 有 5626 行，大量 "DD:1234" 行号引用
游戏更新后 live2ddrag.lua 会变 ⇒ 行号全错 ⇒ 规格书静默失效
```

## 机制

```
docs/LUA_PROVENANCE.md 记录每份 lua 的：md5 / 行数 / 已读函数数 / 最后核对日
本脚本：重新算当前 lua 的 md5，与台账比对
  一致   → 无漂移
  不一致 → 报警，并给出「哪几份变了、变了多少行」
```

## 用法

    py -3 scripts/check_lua_drift.py             # 检查
    py -3 scripts/check_lua_drift.py --update    # 用当前状态更新台账（人工确认后用）

## 退出码

    0 = 无漂移
    1 = 有漂移
    2 = 台账缺失（首次运行，需 --update 建立）
"""
import argparse
import hashlib
import io
import json
import os
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

PROV = os.path.join(ROOT, 'docs', 'LUA_PROVENANCE.md')

# 本项目依赖的真源 lua（按重要性排序）
TRACKED = [
    ('view/ship/live2ddrag.lua', '交互核心（拖拽机本体，67 函数/1547 行）'),
    ('view/ship/live2d.lua', 'L2D 主控（含遮罩）'),
    ('view/ship/live2dpainting.lua', 'scale/mask/live2d_offset 关键段'),
    ('view/ship/live2dconst.lua', 'SaveDragData / 常量枚举'),
    ('view/ship/live2dextend.lua', 'CustomSmoothValue 等扩展'),
    ('mgr/live2dmgr.lua', 'L2D 管理器'),
    ('sharecfg/ship_l2d.lua', '行为配置（ship_l2d.json 的源头）'),
    ('sharecfg/ship_skin_newmainui_shift.lua', '构图位移表'),
    ('sharecfgdata/ship_skin_template.lua', '皮肤表'),
]


def _lua_roots():
    """可能的 lua 根目录（按优先级）。"""
    out = []
    v = (os.environ.get('AL_LUA_ROOT') or '').strip()
    if v:
        out.append(v)
    out.append(r'D:\AzurLaneLuaScripts\CN')
    return out


def _find(rel):
    for root in _lua_roots():
        p = os.path.join(root, rel.replace('/', os.sep))
        if os.path.isfile(p):
            return p
    return None


def _md5(p):
    h = hashlib.md5()
    with io.open(p, 'rb') as f:
        while True:
            b = f.read(1 << 20)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def _lines(p):
    try:
        return len(io.open(p, encoding='utf-8', errors='replace').read().split('\n'))
    except Exception:
        return -1


def scan():
    out = {}
    for rel, desc in TRACKED:
        p = _find(rel)
        if not p:
            out[rel] = {'status': 'MISSING', 'desc': desc}
            continue
        out[rel] = {
            'status': 'OK',
            'path': p,
            'md5': _md5(p),
            'lines': _lines(p),
            'size': os.path.getsize(p),
            'desc': desc,
        }
    return out


def load_prov():
    """从 LUA_PROVENANCE.md 解析台账（markdown 表格）。"""
    if not os.path.isfile(PROV):
        return None
    txt = io.open(PROV, encoding='utf-8', errors='replace').read()
    out = {}
    for line in txt.split('\n'):
        m = (line.strip()
             .replace('|', ' ').split())
        # 表格行形如 | path | md5 | lines | ...
        if len(m) >= 3 and '/' in m[0] and m[1].startswith('`') is False:
            path = m[0]
            md5 = m[1]
            try:
                lines = int(m[2])
            except Exception:
                continue
            if len(md5) == 32 or len(md5) == 12:
                out[path] = {'md5': md5, 'lines': lines}
    return out


def write_prov(cur):
    lines = [
        '# 真源 lua 台账（LUA_PROVENANCE）',
        '',
        '> 由 `scripts/check_lua_drift.py --update` 生成。',
        '> 用途：游戏更新后检测 lua 漂移 ⇒ 规格书（LIVE2D_MECHANISM_SPEC.md）的行号引用可能失效。',
        '',
        '## 已跟踪文件',
        '',
        '| 文件 | md5 | 行数 | 字节 | 说明 |',
        '|---|---|---|---|---|',
    ]
    for rel, info in cur.items():
        if info.get('status') != 'OK':
            lines.append('| %s | MISSING | - | - | %s |' % (rel, info.get('desc', '')))
            continue
        lines.append('| %s | %s | %d | %d | %s |' % (
            rel, info['md5'], info['lines'], info['size'], info.get('desc', '')))
    lines += [
        '',
        '## 漂移处置流程',
        '',
        '```',
        '1. 检测到漂移（md5 变化）',
        '2. 跑 py -3 scripts/verify_spec_refs.py 看哪些行号引用失效',
        '3. 重新核对受影响函数 → 更新 LIVE2D_MECHANISM_SPEC.md 的行号',
        '4. py -3 scripts/check_lua_drift.py --update 记录新台账',
        '5. git commit（message 写明"lua 漂移 + 规格书同步"）',
        '```',
        '',
        '## 历史',
        '',
        '| 日期 | 事件 |',
        '|---|---|',
        '| 2026-12-09 | 建立台账（首次 `--update`） |',
    ]
    io.open(PROV, 'w', encoding='utf-8', newline='\n').write('\n'.join(lines) + '\n')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--update', action='store_true', help='用当前状态更新台账')
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args()

    cur = scan()
    missing = [k for k, v in cur.items() if v.get('status') != 'OK']

    if a.update:
        write_prov(cur)
        print('已更新 %s' % PROV)
        print('  跟踪 %d 份，其中缺失 %d 份' % (len(cur), len(missing)))
        for k in missing:
            print('    ⚠️ %s' % k)
        return 0

    prov = load_prov()
    if prov is None:
        print('台账缺失：%s' % PROV)
        print('首次运行请执行：py -3 scripts/check_lua_drift.py --update')
        return 2

    drift = []
    for rel, info in cur.items():
        if info.get('status') != 'OK':
            drift.append({'file': rel, 'kind': 'MISSING'})
            continue
        old = prov.get(rel)
        if not old:
            drift.append({'file': rel, 'kind': 'NEW', 'now': info['md5'][:12]})
            continue
        if old['md5'] != info['md5']:
            drift.append({
                'file': rel, 'kind': 'CHANGED',
                'old_md5': old['md5'][:12], 'new_md5': info['md5'][:12],
                'old_lines': old['lines'], 'new_lines': info['lines'],
                'delta': info['lines'] - old['lines'],
            })

    if a.json:
        print(json.dumps({'drift': drift}, ensure_ascii=False, indent=2))
        return 1 if drift else 0

    print('=' * 72)
    print('真源 lua 漂移检测 — scripts/check_lua_drift.py')
    print('=' * 72)
    print('\n跟踪 %d 份 lua，台账 %d 条' % (len(cur), len(prov)))

    if not drift:
        print('\n✅ 无漂移（全部 md5 与台账一致）')
        print('=' * 72)
        return 0

    print('\n⚠️ 检测到 %d 处漂移：' % len(drift))
    print('-' * 72)
    for d in drift:
        if d['kind'] == 'MISSING':
            print('  %-46s ❌ 文件缺失' % d['file'])
        elif d['kind'] == 'NEW':
            print('  %-46s 🆕 台账里没有（md5=%s）' % (d['file'], d['now']))
        else:
            print('  %-46s 🔄 md5 %s → %s  行数 %d → %d (%+d)'
                  % (d['file'], d['old_md5'], d['new_md5'],
                     d['old_lines'], d['new_lines'], d['delta']))

    print('\n处置：')
    print('  1) py -3 scripts/verify_spec_refs.py   # 看哪些行号引用失效')
    print('  2) 重新核对受影响函数，更新 LIVE2D_MECHANISM_SPEC.md')
    print('  3) py -3 scripts/check_lua_drift.py --update')
    print('=' * 72)
    return 1


if __name__ == '__main__':
    sys.exit(main())
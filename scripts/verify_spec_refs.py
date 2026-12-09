#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""verify_spec_refs.py — 校验规格书里的真源行号引用是否仍有效。

## 为什么需要

```
docs/LIVE2D_MECHANISM_SPEC.md 有 5626 行，大量 "DD:1234" 形式的行号引用
"DD" 是规格书内部对 live2ddrag.lua 的简称
游戏更新后 lua 变了 ⇒ 这些行号指向的内容可能已经不是说的那个

本脚本：抽出所有 "DD:N" 引用，去当前 lua 里取第 N 行，
        验证它是否"看起来像"规格书描述的东西
```

## 判据（做不到完美，只做粗筛）

```
无法自动判断"语义是否一致"（那需要 LLM）。
但可以做两类硬检查：
  ① 行号是否超出文件范围   ⇒ 必然失效
  ② 该行是否为空行/纯注释  ⇒ 极可能失效（真源引用很少指注释）

⇒ 这两类能抓出大部分漂移，剩下的需要人工核对
```

## 用法

    py -3 scripts/verify_spec_refs.py
    py -3 scripts/verify_spec_refs.py --verbose   # 打印每一处引用

## 退出码

    0 = 全部引用看起来有效
    1 = 有可疑引用
"""
import argparse
import io
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

SPEC = os.path.join(ROOT, 'docs', 'LIVE2D_MECHANISM_SPEC.md')

# "DD" 简称 → 实际文件（相对 AL_LUA_ROOT）
DD_TARGET = 'view/ship/live2ddrag.lua'

# ═══ 文件名 → 实际相对路径 ═══
# 2026-12-09 实测：规格书里写的是裸文件名（如 "mainpaintingview.lua:362"），
# 但这两份文件实际在 view/newmain/ 下，不在 view/ship/ 下。
# 第一版把所有文件都拼成 view/ship/<名>，导致 12 处误报 FILE_MISSING。
FILE_MAP = {
    'live2ddrag.lua':        'view/ship/live2ddrag.lua',
    'live2d.lua':            'view/ship/live2d.lua',
    'live2dpainting.lua':    'view/ship/live2dpainting.lua',
    'live2dconst.lua':       'view/ship/live2dconst.lua',
    'live2dextend.lua':      'view/ship/live2dextend.lua',
    'mainlive2dpainting.lua': 'view/newmain/view/painting/mainlive2dpainting.lua',
    'mainpaintingview.lua':  'view/newmain/view/mainpaintingview.lua',
    'camerafixmgr.lua':      'view/newmain/view/camerafixmgr.lua',
    'spinepainting.lua':     'view/ship/spinepainting.lua',
    'spinepaintingconst.lua': 'view/ship/spinepaintingconst.lua',
}

# 显式文件引用形如 "live2dpainting.lua:231"
FILE_REF = re.compile(r'\b(live2d[a-z]*|mainpaintingview|mainlive2dpainting'
                      r'|spinepainting[a-z]*|camerafixmgr)\.lua:(\d+)')
# 简称引用形如 "DD:1234" 或 "DD: 1234"
DD_REF = re.compile(r'\bDD[:：]\s*(\d+)')


def _lua_roots():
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


def _readlines(p):
    try:
        return io.open(p, encoding='utf-8', errors='replace').read().split('\n')
    except Exception:
        return []


def _suspicious(line):
    """空行或纯注释 ⇒ 极可能失效。"""
    s = (line or '').strip()
    if not s:
        return 'EMPTY'
    if s.startswith('--'):
        return 'COMMENT'
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--verbose', action='store_true')
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args()

    if not os.path.isfile(SPEC):
        print('规格书不存在：%s' % SPEC)
        return 2

    txt = io.open(SPEC, encoding='utf-8', errors='replace').read()
    lines = txt.split('\n')

    # 收集引用：(规格书行号, 目标文件, lua 行号, 原文)
    refs = []
    for i, ln in enumerate(lines, 1):
        for m in DD_REF.finditer(ln):
            refs.append((i, DD_TARGET, int(m.group(1)), ln.strip()[:80]))
        for m in FILE_REF.finditer(ln):
            fname = m.group(1) + '.lua'
            target = FILE_MAP.get(fname)
            if target is None:
                # 未在映射表里：记为未知目标，最后由 bad 报出来
                target = 'UNKNOWN:' + fname
            refs.append((i, target, int(m.group(2)), ln.strip()[:80]))

    if not refs:
        print('规格书里没有找到行号引用')
        return 0

    # 按目标文件分组加载
    cache = {}
    for _, target, _, _ in refs:
        if target in cache:
            continue
        if target.startswith('UNKNOWN:'):
            cache[target] = None
            continue
        p = _find(target)
        cache[target] = _readlines(p) if p else None

    bad = []
    for spec_line, target, lua_line, snippet in refs:
        if target.startswith('UNKNOWN:'):
            bad.append({'spec_line': spec_line, 'target': target, 'lua_line': lua_line,
                        'reason': 'NOT_IN_FILE_MAP'})
            continue
        content = cache.get(target)
        if content is None:
            bad.append({'spec_line': spec_line, 'target': target, 'lua_line': lua_line,
                        'reason': 'FILE_MISSING'})
            continue
        if lua_line < 1 or lua_line > len(content):
            bad.append({'spec_line': spec_line, 'target': target, 'lua_line': lua_line,
                        'reason': 'OUT_OF_RANGE', 'total': len(content)})
            continue
        why = _suspicious(content[lua_line - 1])
        if why:
            bad.append({'spec_line': spec_line, 'target': target, 'lua_line': lua_line,
                        'reason': why,
                        'content': (content[lua_line - 1] or '')[:60]})

    if a.json:
        print(json.dumps({'total_refs': len(refs), 'suspicious': bad},
                         ensure_ascii=False, indent=2))
        return 1 if bad else 0

    print('=' * 74)
    print('规格书行号校验 — scripts/verify_spec_refs.py')
    print('=' * 74)
    print('规格书 %d 行，共 %d 处行号引用' % (len(lines), len(refs)))
    by_file = {}
    for _, t, _, _ in refs:
        by_file[t] = by_file.get(t, 0) + 1
    for t, n in sorted(by_file.items(), key=lambda x: -x[1]):
        loaded = '✅' if cache.get(t) is not None else '❌ 文件缺失'
        print('  %-42s %3d 处  %s' % (t, n, loaded))

    if a.verbose and not bad:
        print('\n全部引用：')
        for spec_line, target, lua_line, snippet in refs[:40]:
            c = cache.get(target) or []
            got = (c[lua_line - 1] if 0 < lua_line <= len(c) else '<越界>')
            print('  规格L%-5d → %s:%-5d  %s' % (spec_line, target.split('/')[-1],
                                                lua_line, (got or '').strip()[:60]))

    if not bad:
        print('\n✅ 全部 %d 处引用看起来有效（行号在范围内、非空行/注释）' % len(refs))
        print('=' * 74)
        return 0

    print('\n⚠️ %d 处可疑引用：' % len(bad))
    print('-' * 74)
    for b in bad:
        extra = ''
        if b['reason'] == 'OUT_OF_RANGE':
            extra = '（文件只有 %d 行）' % b['total']
        elif b.get('content') is not None:
            extra = '  内容: %r' % b['content']
        print('  规格L%-5d → %s:%-5d  %-14s%s'
              % (b['spec_line'], b['target'].split('/')[-1],
                 b['lua_line'], b['reason'], extra))
    print('\n处置：逐个核对上面列出的位置，把规格书里的行号改到当前 lua 的正确位置')
    print('=' * 74)
    return 1


if __name__ == '__main__':
    sys.exit(main())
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
    # ═══ 2026-12-09 审核发现漏掉的 6 个（共 20 处引用）═══
    'mainpaintingshift.lua':    'view/newmain/theme/mainpaintingshift.lua',      # 7 处
    'newmainmellowtheme.lua':   'view/newmain/theme/newmainmellowtheme.lua',     # 6 处
    'newmainclassictheme.lua':  'view/newmain/theme/newmainclassictheme.lua',    # 1 处
    'event.lua':                'framework/tolua/event.lua',                      # 3 处
    'time.lua':                 'framework/tolua/unityengine/time.lua',          # 2 处
    'mathssupport.lua':         'support/helpers/mathssupport.lua',              # 1 处
}

# ═══ 2026-12-09 审核发现两个 blocker，已修 ═══
# ## blocker 1：FILE_REF 是白名单正则，静默漏掉 20/79 处引用
# ```
# 旧：r'\b(live2d[a-z]*|mainpaintingview|mainlive2dpainting|spinepainting[a-z]*|camerafixmgr)\.lua:(\d+)'
# 实测规格书有 79 处 `文件.lua:N`，旧正则只抓到 59 处
# 漏的：mainpaintingshift.lua(7) / newmainmellowtheme.lua(6) / event.lua(3)
#       time.lua(2) / newmainclassictheme.lua(1) / mathssupport.lua(1)
# ⇒ 漏的形式是**静默**：名字不在白名单 ⇒ 既不进 refs，也不报 NOT_IN_FILE_MAP
# ⇒ 补全映射后立刻抓到 2 处真错误（mainpaintingshift.lua:31 和 :27 都是空行）
# ```
# ## blocker 2：判据无内容区分力
# ```
# 旧判据只有：越界 / 空行 / 纯注释
# 审核实测：把 25 个引用行全部替换为完全不同的代码（行数不变）
#   ⇒ 仍然「全部 59 处引用看起来有效」EXIT=0
# ⇒ 只能撞运气发现漂移（行移位后恰好落到空行）
# ```
# ## 修法
# ```
# ① FILE_REF 改成通用匹配 `([A-Za-z0-9_]+)\.lua:(\d+)`，未知名字报 NOT_IN_FILE_MAP
# ② 加**内容指纹**：把 lua:N 那行的规范化文本（去空白）记进台账，
#    比对时不同即报 CONTENT_DRIFT —— 这是唯一能挡住"内容变了但行数没变"的办法
# ```

# 通用：任何 `名字.lua:N` 或 `名字.lua:N-M`
# ═══ 2026-12-09 审核发现：必须支持区间 :N-M ═══
# ```
# 规格书有 44 处 `文件.lua:N-M` 区间形态，旧正则只匹配 `:N` 单点
# ⇒ 区间的 -M 端点从不被校验
# ⇒ 实测：把 mainpaintingshift.lua L25（被 :24-26 覆盖）改成完全不同内容
#         ⇒ 仍报「79 处全部有效」EXIT=0 —— 区间假绿
# ```
# 现在 group(2)=起点, group(3)=终点（可选）
FILE_REF = re.compile(r'\b([A-Za-z0-9_]+)\.lua[:：](\d+)(?:\s*[-–~]\s*(\d+))?')
# DD 简称（实测规格书里 0 处，保留以便未来）
DD_REF = re.compile(r'\bDD[:：]\s*(\d+)')

# 内容指纹台账（与 LUA_PROVENANCE 并列）
FINGERPRINT = os.path.join(ROOT, 'docs', 'SPEC_REF_FINGERPRINTS.json')


def _norm_line(s):
    """行的规范化文本：去首尾空白 + 压缩内部空白 + 去行尾注释。"""
    s = (s or '').strip()
    # 去 lua 行尾注释（不处理字符串内的 --，够用）
    i = s.find('--')
    if i > 0:
        s = s[:i].rstrip()
    return re.sub(r'\s+', ' ', s)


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


def _find_all(name):
    """找同名 lua 的所有副本（用于诊断 FILE_MAP 是否选错）。"""
    out = []
    for root in _lua_roots():
        if not os.path.isdir(root):
            continue
        for dirpath, dirnames, filenames in os.walk(root):
            if name in filenames:
                out.append(os.path.join(dirpath, name))
    return out


def check_ambiguous_maps():
    """检查 FILE_MAP 里的映射是否存在**同名多副本**歧义。

    ## 为什么必须查（2026-12-09 审核发现）
    ```
    event.lua 有 3 个副本：
      framework/event      13 行
      framework/notify    247 行
      framework/tolua     232 行  ← 规格书指的是这个（L4642 明确写了路径）
    我第一版把 FILE_MAP 映射到 framework/event（13 行）
    ⇒ 规格书 L4641/4642/4656 三处报 OUT_OF_RANGE（假错）
    ⇒ 规格书本身是对的，是我的映射选错了
    ```
    ## 判据
    ```
    对每个 FILE_MAP 项，找同名副本；
    若 >1 个，报告歧义 + 各副本行数，提醒人工确认选对
    ```
    """
    amb = []
    seen = set()
    for fname, rel in FILE_MAP.items():
        if fname in seen or fname == 'live2ddrag.lua':
            continue
        seen.add(fname)
        copies = _find_all(fname)
        if len(copies) > 1:
            rows = []
            for c in copies:
                n = len(_readlines(c))
                chosen = '  ← FILE_MAP 选的是这个' if \
                    os.path.normpath(c).endswith(os.path.normpath(rel)) else ''
                rows.append('%s (%d 行)%s' % (
                    c.replace(os.path.sep, '/').split('/CN/')[-1], n, chosen))
            amb.append({'file': fname, 'copies': rows})
    return amb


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
    ap.add_argument('--update-fp', action='store_true', dest='update_fp',
                    help='建立/更新内容指纹台账（docs/SPEC_REF_FINGERPRINTS.json）')
    a = ap.parse_args()

    if not os.path.isfile(SPEC):
        print('规格书不存在：%s' % SPEC)
        return 2

    txt = io.open(SPEC, encoding='utf-8', errors='replace').read()
    lines = txt.split('\n')

    # 收集引用：(规格书行号, 目标文件, lua 行号, 原文, strict)
    refs = []
    warnings = []
    for i, ln in enumerate(lines, 1):
        for m in DD_REF.finditer(ln):
            refs.append((i, DD_TARGET, int(m.group(1)), ln.strip()[:80], True))
        for m in FILE_REF.finditer(ln):
            # 通用 FILE_REF 的 group(1) 是名字（不含 .lua），补回来
            fname = m.group(1) + '.lua'
            target = FILE_MAP.get(fname)
            if target is None:
                # 未在映射表里：记为未知目标，最后由 bad 报 NOT_IN_FILE_MAP
                # ⚠️ 2026-12-09 修：旧白名单正则会让这些名字**静默消失**
                #   （20/79 处引用被漏掉），现在通用匹配 + UNKNOWN 标记 = 显式暴露
                target = 'UNKNOWN:' + fname
            l0 = int(m.group(2))
            l1 = int(m.group(3)) if m.group(3) else l0
            # ═══ 区间 :N-M 的处理（2026-12-09 二次修正）═══
            # ## 第一次改错在哪
            # ```
            # 把区间内**每行**都当独立引用进 refs
            # ⇒ 1024 处，147 处报 EMPTY
            # ⇒ 但绝大多数是函数体之间的**正常空行**
            #   （区间 :314-358 表示"这一段整体"，不是"每行都必须非空"）
            # ⇒ 判据过度严格 = 噪声，会把真问题淹没
            # ```
            # ## 正确做法
            # ```
            # ① 端点（l0 和 l1）做「非空/非注释」检查（这是真错误信号）
            # ② 区间内每一行都记**内容指纹**（改任意一行都能抓到）
            # ③ 区间内部不报 EMPTY（合法空行）
            # ```
            if l1 < l0:
                l0, l1 = l1, l0
            # ═══ 截断处理（2026-12-09 第三次修正，审核发现两个缺口）═══
            # ## 第一版截断到 60 行造成的问题
            # ```
            # ① 2 个真实长区间尾部无保护：
            #    规格L1994 live2ddrag.lua:121-203      span=82 ⇒ 后 22 行裸奔
            #    规格L3153 live2dpainting.lua:1199-1277 span=78 ⇒ 后 18 行裸奔
            #    实测 L202 / L1270 改成完全不同内容 ⇒ rc=0 未报
            # ② 掩盖 OUT_OF_RANGE：
            #    规格写 live2ddrag.lua:100-9000（span 8900，真越界）
            #    ⇒ 先截到 l0+60 ⇒ 再判范围 ⇒ 永远合法 ⇒ 静默通过
            # ```
            # ## 修法
            # ```
            # ① 原始 l1 单独保留，先把 l1 作为**端点**登记（越界就会报）
            # ② 指纹范围放宽到 200 行（覆盖实测最大 span 82）
            # ③ 超 200 才截断，且打警告
            # ```
            raw_l1 = l1
            FP_MAX = 200
            trunc = False
            if l1 - l0 > FP_MAX:
                l1_fp = l0 + FP_MAX
                trunc = True
            else:
                l1_fp = l1

            # 端点：l0 严格检查
            refs.append((i, target, l0, ln.strip()[:80], True))
            # 原始 l1 也要做端点检查（若越界，后面循环会报 OUT_OF_RANGE）
            if raw_l1 != l0:
                refs.append((i, target, raw_l1, ln.strip()[:80], True))
            # 区间内部（l0+1 .. l1_fp）：只记指纹
            for _ln in range(l0 + 1, l1_fp + 1):
                if _ln == raw_l1:
                    continue          # 端点已登记
                refs.append((i, target, _ln, ln.strip()[:80], False))
            if trunc:
                warnings.append(
                    '规格L%d 区间 %s:%d-%d span=%d 超 %d，指纹只覆盖到 %d'
                    % (i, target.split('/')[-1], l0, raw_l1, raw_l1 - l0,
                       FP_MAX, l1_fp))

    if not refs:
        print('规格书里没有找到行号引用')
        return 0

    # 按目标文件分组加载
    cache = {}
    for _, target, _, _, _ in refs:
        if target in cache:
            continue
        if target.startswith('UNKNOWN:'):
            cache[target] = None
            continue
        p = _find(target)
        cache[target] = _readlines(p) if p else None

    bad = []
    # 内容指纹比对（blocker 2 的修法）
    fps = {}
    if os.path.isfile(FINGERPRINT):
        try:
            fps = json.load(io.open(FINGERPRINT, encoding='utf-8'))
        except Exception:
            fps = {}
    content_drifts = []
    fp_now = {}

    for spec_line, target, lua_line, snippet, strict in refs:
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
            # 越界：区间内部也报（说明区间超出文件）
            bad.append({'spec_line': spec_line, 'target': target, 'lua_line': lua_line,
                        'reason': 'OUT_OF_RANGE', 'total': len(content)})
            continue
        # ⚠️ 空行/注释检查只对**端点**做（strict=True）
        #    区间内部的正常空行不是错误（函数体之间必有空行）
        if strict:
            why = _suspicious(content[lua_line - 1])
            if why:
                bad.append({'spec_line': spec_line, 'target': target, 'lua_line': lua_line,
                            'reason': why,
                            'content': (content[lua_line - 1] or '')[:60]})
                continue

        # 内容指纹
        key = '%s:%d' % (target, lua_line)
        cur_norm = _norm_line(content[lua_line - 1])
        fp_now[key] = cur_norm
        old = fps.get(key)
        if old is not None and old != cur_norm:
            content_drifts.append({
                'spec_line': spec_line, 'target': target, 'lua_line': lua_line,
                'old': old[:70], 'now': cur_norm[:70],
            })

    if a.json:
        print(json.dumps({'total_refs': len(refs), 'suspicious': bad,
                          'content_drifts': content_drifts},
                         ensure_ascii=False, indent=2))
        return 1 if (bad or content_drifts) else 0

    if a.update_fp:
        io.open(FINGERPRINT, 'w', encoding='utf-8', newline='\n').write(
            json.dumps(fp_now, ensure_ascii=False, indent=1, sort_keys=True))
        print('已写内容指纹台账: %s（%d 条）' % (FINGERPRINT, len(fp_now)))
        return 0

    print('=' * 74)
    print('规格书行号校验 — scripts/verify_spec_refs.py')
    print('=' * 74)
    print('规格书 %d 行，共 %d 处行号引用' % (len(lines), len(refs)))
    by_file = {}
    for _, t, _, _, _ in refs:
        by_file[t] = by_file.get(t, 0) + 1
    for t, n in sorted(by_file.items(), key=lambda x: -x[1]):
        loaded = '✅' if cache.get(t) is not None else '❌ 文件缺失/未映射'
        print('  %-48s %3d 处  %s' % (t, n, loaded))

    if not fps:
        print()
        print('⚠️ 内容指纹台账不存在：%s' % FINGERPRINT)
        print('   当前只能做「范围/空行/注释」三类粗检查，发现不了"内容变了但行数没变"。')
        print('   建立台账：py -3 scripts/verify_spec_refs.py --update-fp')

    # 同名多副本歧义（2026-12-09 审核发现 event.lua 有 3 个副本）
    amb = check_ambiguous_maps()
    if amb:
        print()
        print('⚠️ FILE_MAP 存在同名多副本歧义（选错会报假错）：')
        for _amb_item in amb:
            print('  %s:' % _amb_item['file'])
            for _c in _amb_item['copies']:
                print('    %s' % _c)

    if a.verbose and not bad:
        print('\n全部引用：')
        for spec_line, target, lua_line, snippet, _st in refs[:40]:
            c = cache.get(target) or []
            got = (c[lua_line - 1] if 0 < lua_line <= len(c) else '<越界>')
            print('  规格L%-5d → %s:%-5d  %s' % (spec_line, target.split('/')[-1],
                                                lua_line, (got or '').strip()[:60]))

    if not bad and not content_drifts:
        print('\n✅ 全部 %d 处引用有效（范围内 + 非空行/注释 + 内容指纹一致）' % len(refs))
        print('=' * 74)
        return 0

    if bad:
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

    if content_drifts:
        print('\n🔴 %d 处**内容漂移**（行号对但内容变了）：' % len(content_drifts))
        print('-' * 74)
        for d in content_drifts:
            print('  规格L%-5d → %s:%-5d' % (d['spec_line'], d['target'].split('/')[-1],
                                             d['lua_line']))
            print('      台账: %s' % d['old'])
            print('      现在: %s' % d['now'])

    print('\n处置：逐个核对上面列出的位置，把规格书里的行号改到当前 lua 的正确位置')
    print('=' * 74)
    return 1


if __name__ == '__main__':
    sys.exit(main())
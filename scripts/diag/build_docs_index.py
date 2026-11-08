#!/usr/bin/env python3
"""S816 建文档索引（目标阶段0 明确要求：「切分 22729 行文档建索引」）。

## 现状（实测）
```
docs/TROUBLESHOOTING.md  9388 行 / 166 个 ## + 709 个 ###
docs/WORKFLOWS.md        3749 行 / 181 个 WF- 条目
docs/DEV_LOG.md          19.1 KB
docs/SOURCE_OF_TRUTH.md  23.4 KB
另有 48 个归档文件在 docs/archive/
⇒ **没有索引** ⇒ 查一条历史结论要全文搜
```

## 本脚本产出 `docs/INDEX.md`
```
① 顶层文档清单（含行数/大小/用途一句话）
② TROUBLESHOOTING 的**全部 ## 章节**（含行号锚点，方便跳转）
③ WORKFLOWS 的**全部 WF- 条目**（含行号）
④ 归档文件清单
⑤ 按关键词的**主题索引**（把常见排查主题映射到章节号）
```
⚠️ 索引必须是**可重新生成**的（数据源改了就重跑），不是手写快照。
⚠️ 判据：每条索引项必须带**真实行号**，且行号指向的行确实匹配该标题
"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
DOCS = os.path.join(ROOT, 'docs')
OUT = os.path.join(DOCS, 'INDEX.md')


def read_lines(p):
    if not os.path.isfile(p):
        return []
    return io.open(p, encoding='utf-8', errors='ignore').read().replace('\r\n', '\n').split('\n')


def scan_h2(lines):
    """收集 ## 级章节（跳过代码块内的）。返回 [(行号, 标题)]"""
    out = []
    in_fence = False
    for i, l in enumerate(lines):
        s = l.rstrip()
        if s.lstrip().startswith('```'):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        if re.match(r'^##\s+\S', s):
            out.append((i + 1, s[3:].strip()))
    return out


def scan_wf(lines):
    """收集 WF- 编号条目标题（## 或 ### 级，含 WF-数字）"""
    out = []
    seen = set()
    in_fence = False
    for i, l in enumerate(lines):
        s = l.rstrip()
        if s.lstrip().startswith('```'):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        m = re.match(r'^(#{2,4})\s+(.*)$', s)
        if not m:
            continue
        title = m.group(2).strip()
        wm = re.match(r'^(WF-\d+)\b', title)
        if wm and wm.group(1) not in seen:
            seen.add(wm.group(1))
            out.append((i + 1, title))
    return out


def main():
    td = os.path.join(DOCS, 'TROUBLESHOOTING.md')
    wf = os.path.join(DOCS, 'WORKFLOWS.md')
    td_l = read_lines(td)
    wf_l = read_lines(wf)

    h2 = scan_h2(td_l)
    wfs = scan_wf(wf_l)

    # 自测：抽样验证行号指向的行确实匹配
    def verify(lines, items, pat):
        bad = []
        for ln, title in items[:20]:
            if ln - 1 >= len(lines):
                bad.append((ln, 'OUT_OF_RANGE', title)); continue
            actual = lines[ln - 1]
            m = re.match(pat, actual)
            if not m:
                bad.append((ln, 'MISMATCH', actual.strip()[:60]))
            else:
                got = m.group(m.lastindex) if m.lastindex else actual
                if title[:12] not in actual:
                    bad.append((ln, 'TITLE_DIFF', {'want': title[:30],
                                                    'got': actual.strip()[:40]}))
        return bad

    bad_h2 = verify(td_l, h2, r'^##\s+(\S.*)$')
    bad_wf = verify(wf_l, wfs, r'^#{2,4}\s+(WF-\d+.*)$')
    print('自测 TROUBLESHOOTING ##: 抽样 20，异常 %d' % len(bad_h2))
    for b in bad_h2[:3]:
        print('   ', b)
    print('自测 WORKFLOWS WF-: 抽样 20，异常 %d' % len(bad_wf))
    for b in bad_wf[:3]:
        print('   ', b)
    if bad_h2 or bad_wf:
        print('❌ 索引行号不可信 ⇒ 拒绝写盘（仪器自测失败）')
        return 1

    # 归档清单
    adir = os.path.join(DOCS, 'archive')
    arch = []
    if os.path.isdir(adir):
        for f in sorted(os.listdir(adir)):
            p = os.path.join(adir, f)
            if os.path.isfile(p):
                arch.append((f, os.path.getsize(p)))
    print('归档文件: %d' % len(arch))

    # 主题索引（把常见排查主题映射到章节号）
    TOPICS = [
        ('Live2D 判定区/点击', [r'判定区', r'HitArea', r'命中']),
        ('Live2D 参数/曲线', [r'参数', r'曲线', r'smooth', r'参数平滑']),
        ('Live2D 时间/帧率', [r'ticker', r'帧率', r'deltaMS', r'fps']),
        ('动作/播放', [r'动作', r'motion', r'播放', r'startMotion']),
        ('语音/台词/字幕', [r'语音', r'台词', r'字幕', r'voice']),
        ('装扮/pin 层', [r'装扮', r'costume', r'pin']),
        ('change/listener 通道', [r'change', r'listener', r'通道']),
        ('探针/仪器缺陷', [r'探针', r'仪器', r'假绿', r'假红']),
        ('服务器/进程', [r'服务器', r'server', r'进程', r'Job']),
        ('磁盘/卫生', [r'磁盘', r'\.diag', r'配额', r'归档']),
    ]

    lines_out = []
    A = lines_out.append
    A('# docs 索引（自动生成，勿手改）')
    A('')
    A('> 本文件由 `scripts/diag/build_docs_index.py` 生成。')
    A('> 数据源变化后**重跑**，不要手写。')
    A('')
    A('## 1. 顶层文档')
    A('')
    A('| 文件 | 行数 | 大小 | 用途 |')
    A('|---|---|---|---|')
    DOC_DESC = {
        'TROUBLESHOOTING.md': '问题 → 根因 → 修法（只追加，全部历史判据）',
        'WORKFLOWS.md': '可复用流程（WF-n，含判据/踩坑/涉及文件）',
        'SOURCE_OF_TRUTH.md': '真源对照（Lua 机制 ↔ 本页实现）',
        'DEV_LOG.md': '操作手册（历史主文档）',
        'TODO_live2d_2026-11-03.md': 'Live2D 待办（历史）',
    }
    for f in sorted(os.listdir(DOCS)):
        p = os.path.join(DOCS, f)
        if not os.path.isfile(p) or not f.endswith('.md'):
            continue
        if f == 'INDEX.md':
            continue
        ls = read_lines(p)
        A('| [%s](%s) | %d | %.1f KB | %s |'
          % (f, f, len(ls), os.path.getsize(p) / 1024.0,
             DOC_DESC.get(f, '—')))
    A('')
    A('## 2. 主题 → 章节（快速定位）')
    A('')
    for topic, pats in TOPICS:
        hits = []
        for ln, title in h2:
            for pat in pats:
                if re.search(pat, title, re.I):
                    hits.append((ln, title)); break
        if not hits:
            continue
        A('### %s' % topic)
        A('')
        for ln, title in hits[:12]:
            A('- [%s](TROUBLESHOOTING.md#L%d) — TROUBLESHOOTING.md:%d'
              % (title, ln, ln))
        if len(hits) > 12:
            A('- …… 另有 %d 条（见下方全量清单）' % (len(hits) - 12))
        A('')
    A('## 3. TROUBLESHOOTING 全量章节（%d 个）' % len(h2))
    A('')
    for ln, title in h2:
        A('- [%s](TROUBLESHOOTING.md#L%d) — L%d' % (title, ln, ln))
    A('')
    A('## 4. WORKFLOWS 全量条目（%d 个）' % len(wfs))
    A('')
    for ln, title in wfs:
        A('- [%s](WORKFLOWS.md#L%d) — L%d' % (title, ln, ln))
    A('')
    A('## 5. 归档（%d 个）' % len(arch))
    A('')
    for f, sz in arch:
        A('- [archive/%s](archive/%s) — %.1f KB' % (f, f, sz / 1024.0))
    A('')

    io.open(OUT, 'w', encoding='utf-8', newline='\n').write('\n'.join(lines_out) + '\n')
    print('✅ 已写 %s' % OUT)
    print('   章节 %d / WF 条目 %d / 归档 %d / 总行数 %d'
          % (len(h2), len(wfs), len(arch), len(lines_out)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
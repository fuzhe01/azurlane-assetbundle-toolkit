#!/usr/bin/env python3
"""文档路径引用体检 —— 实现技能 §39 的「抽出所有路径逐个核对」检查法。

## 为什么需要它（2026-11-15）
目标里写着「已通读 `mainpaintingview.lua`、`mainlive2dpainting.lua` 30/30」，
但这两个文件**根本不在 `view/ship/` 下**（实际在 `view/newmain/view/`）。
⇒ 按错误路径读不到 ⇒ 28 + 30 个函数**从未被读过**，「已通读」是假的。

**这个错误持续了多轮没被发现**，因为没人去核路径本身。

## 检什么
```
P1 docs/*.md 里出现的 `xxx.lua` 文件名，必须在真源目录里存在
P2 带目录前缀的路径（view/... / sharecfg/... / support/...）必须整体可解析
P3 形如 `file.lua:NNN` 的行号引用不得越界
P4 每条 file.lua:NNN 引用，回真源读该行区间，落盘可复核的内容抽样
   （只核「区间存在且非空」，不做语义猜测 —— 反编译后函数名会变，
     如 live2ddrag.lua:1412 实际是 `elseif slot0.firstStop`，
     硬套文档里的 `checkClickAction` 会造假失败，见技能 §35 第⑤类）
```
排除：`view.lua` 这类被正则截断的碎片、带 `错：` / `不存在` 标记的**故意反例**、
`xxx.lua` / `file.lua` 这类文档在描述判据规则时用的**示例文本**。

## 退出码
0 全部通过 / 1 有问题
"""
import io
import os
import re
import sys

ROOT = r'D:\azurlane-assetbundle-toolkit'
LUA = r'D:\AzurLaneLuaScripts\CN'
DOCS = os.path.join(ROOT, 'docs')
sys.stdout.reconfigure(encoding='utf-8')

# 故意写成"不存在"的反例行 —— 这些不算错
EXEMPT_MARKERS = ('不存在', '错：', '错:', '旧路径', '路径是错的',
                  '缺文件', '缺 |', '缺少', '不存在于')
# 项目自己的流程步骤名 / 文档里描述判据规则时的示例文本（不是真实 lua 文件）
# ★ 2026-11-15 逐项审查补：WORKFLOWS.md 的 WF-xx 正文里
#   「xxx.lua 必须在 AzurLaneLuaScripts 里存在」「file.lua:NNN 不得超出…」
#   是**规则示例**，不是引用；旧版把它们当缺失文件报 P1（2 条误报）。
NOT_A_FILE = {'cfg.lua', 'xxx.lua', 'file.lua'}


def build_index():
    idx = {}
    for root, dirs, files in os.walk(LUA):
        for f in files:
            if f.endswith('.lua'):
                idx.setdefault(f.lower(), []).append(os.path.join(root, f))
    return idx


def total_issues(*groups):
    """有问题的检查项数（P1/P2/P3/P4 各算 1 项），用于汇总行。"""
    return sum(1 for g in groups if g)


def main():
    if not os.path.isdir(LUA):
        print('真源目录不存在: %s' % LUA)
        return 1
    idx = build_index()
    print('真源 lua 文件数: %d' % len(idx))

    bad_name, bad_path, bad_line = [], [], []
    samples = []          # P4：行号引用 → 真源内容抽样（可复核证据）
    bad_sample = []       # P4：区间不存在/全空
    scanned = 0
    for fn in sorted(os.listdir(DOCS)):
        if not fn.endswith('.md'):
            continue
        p = os.path.join(DOCS, fn)
        try:
            s = io.open(p, encoding='utf-8', errors='replace').read()
        except Exception:
            continue
        scanned += 1
        for ln, line in enumerate(s.split('\n'), 1):
            exempt = any(mk in line for mk in EXEMPT_MARKERS)

            # P1：文件名级
            for m in re.finditer(r'([A-Za-z_][\w]*\.lua)', line):
                name = m.group(1)
                if name.lower() in {x.lower() for x in NOT_A_FILE}:
                    continue
                if name.lower() not in idx:
                    if not exempt:
                        bad_name.append((fn, ln, name, line.strip()[:80]))

            # P2：带目录前缀的完整路径
            for m in re.finditer(r'((?:view|sharecfg|support)[\w/\\]*\.lua)', line):
                rel = m.group(1).replace('/', os.sep).replace('\\', os.sep)
                full = os.path.join(LUA, rel)
                if not os.path.exists(full):
                    # 排除被正则从更长文件名里截出来的碎片
                    base = os.path.basename(rel).lower()
                    if base == 'view.lua':
                        continue
                    if not exempt:
                        bad_path.append((fn, ln, m.group(1), line.strip()[:80]))

            # P3：行号越界
            for m in re.finditer(r'([A-Za-z_][\w]*\.lua)[:](\d+)(?:-(\d+))?', line):
                name, a, b = m.group(1).lower(), int(m.group(2)), m.group(3)
                if name not in idx:
                    continue
                # ⚠️ 2026-11-15：**同名文件可能有多个**（`event.lua` 有 3 个：
                #   framework/event / framework/notify / framework/tolua）。
                #   旧写法取 `idx[name][0]` ⇒ 取到 13 行的那个 ⇒ 判行号越界（假失败）。
                #   改为取**行数最多的**（最可能是文档引用的主文件）。
                best = 0
                for _p in idx[name]:
                    try:
                        _n = len(io.open(_p, encoding='utf-8',
                                         errors='replace').read().split('\n'))
                    except Exception:
                        continue
                    if _n > best:
                        best = _n
                n = best
                if n == 0:
                    continue
                hi = int(b) if b else a
                if hi > n and not exempt:
                    bad_line.append((fn, ln, '%s:%s' % (m.group(1), hi),
                                     '文件只有 %d 行' % n))
                # ---- P4：内容抽样（只核区间存在且非空，不做语义猜测）----
                if not exempt and a <= n:
                    # ★ 2026-11-15 二次修正：**同名文件不能靠「行数最多」选**。
                    #   实测 `event.lua` 有 3 个：
                    #     framework/event   13 行
                    #     framework/notify 247 行（行数最多，但 L224 是空行）
                    #     framework/tolua  232 行（L224 = 'uv0:SetFixedDelta(slot0)'）
                    #   TROUBLESHOOTING.md:10805 引用的正是 tolua 那个，
                    #   旧口径取 notify ⇒ 假报「区间全空」。
                    #   ⇒ 正解：同名候选里，选**引用行区间有非空内容**的那个；
                    #     全部候选都空才报问题（此时才是真失效）。
                    chosen = None
                    for _p in idx[name]:
                        try:
                            _L = io.open(_p, encoding='utf-8',
                                         errors='replace').read().split('\n')
                        except Exception:
                            continue
                        if a > len(_L):
                            continue
                        _seg = '\n'.join(_L[max(1, a)-1:min(hi, len(_L))])
                        _ne = [x for x in _seg.split('\n') if x.strip()]
                        if _ne:
                            chosen = (_p, _ne)
                            break
                    if chosen:
                        _p, nonempty = chosen
                        head = nonempty[0].strip()[:100]
                        samples.append({'doc': fn, 'doc_line': ln,
                                        'ref': '%s:%s' % (m.group(1), a),
                                        'src': os.path.relpath(_p, LUA),
                                        'range': [a, hi], 'lines': len(nonempty),
                                        'head': head})
                    else:
                        bad_sample.append((fn, ln, m.group(1),
                                           '所有同名候选在 %d-%d 区间均无内容' % (a, hi)))

    print('扫描 md 文件: %d' % scanned)
    print()

    def show(title, rows, ok):
        print('%s %-30s %s' % ('✅' if ok else '❌', title,
                               ('问题 %d 条' % len(rows)) if rows else '无'))
        for r in rows[:12]:
            print('     %s:%s  %s  |  %s' % r)
        if len(rows) > 12:
            print('     ... 另有 %d 条' % (len(rows) - 12))

    show('P1 文件名可解析', bad_name, not bad_name)
    show('P2 完整路径可解析', bad_path, not bad_path)
    show('P3 行号不越界', bad_line, not bad_line)
    show('P4 行号区间内容非空', bad_sample, not bad_sample)
    print()
    print('  P4 抽样 %d 条（落盘 .diag/doc_ref_samples.json，供逐字复核）' % len(samples))
    for s in samples[:3]:
        print('     %s:%s → %s  | %s' % (s['doc'], s['doc_line'], s['ref'], s['head'][:70]))
    try:
        import json
        out = os.path.join(ROOT, '.diag', 'doc_ref_samples.json')
        io.open(out, 'w', encoding='utf-8').write(json.dumps(
            samples, ensure_ascii=False, indent=1))
    except Exception:
        pass

    total = len(bad_name) + len(bad_path) + len(bad_line) + len(bad_sample)
    print()
    print('=' * 74)
    print('  合计问题 %d 条' % total)
    # ★ 2026-11-15：统一回归的 parse_counts 认「通过 N / 失败 M」汇总行。
    #   本脚本原来只输出「合计问题 N 条」⇒ ok_n/bad_n 恒 None（第 42 轮同类坑）。
    n_ok = 4 - total_issues(bad_name, bad_path, bad_line, bad_sample)
    print('  通过 %d / 失败 %d / N/A 0' % (n_ok, 4 - n_ok))
    return 0 if total == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
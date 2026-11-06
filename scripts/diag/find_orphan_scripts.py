# -*- coding: utf-8 -*-
"""判定 scripts/diag 顶层哪些脚本是**孤立**的（可安全归档），并逐条给出证据。

判据（三条全中才算孤立，缺一条即保留）：

  ① 不出现在 `wf16_regression.py` 的 STEPS 里（回归闸门直接点名的必须留在原位）
  ② 不被 `scripts/` 下**任何**代码文件引用（.py/.ps1/.bat/.js，**含 scripts/diag 内部互引**）
  ③ 不被文档引用：`docs/**/*.md`（含 `archive/`）、`.agents/skills/**/*.md`、
     `PROJECT_STATUS.md` / `AGENTS.md` / `README.md`

⚠️ 判据 ② 的坑（本脚本第一版就错在这）：把"候选自身"从引用源里剔掉是对的，
   但若把**全部候选**从引用源里剔掉，`scripts/diag` 内部的互相引用就永远看不见 ——
   实测那一刻"被代码引用"只剩 1 个（假绿）。必须逐个文件只排除**它自己**。

⚠️ 并发会话（2026-11-06 实测）：另一个会话正在往 `scripts/diag/` 落新脚本。
   候选集只取 `git ls-files`（已跟踪），未跟踪文件既不能被 `git mv`（git 会报 pathspec 错），
   也不该由本轮判定去留 ⇒ 单独列出、不动。

用法:
  py -3 scripts/diag/find_orphan_scripts.py              # 只打印统计与明细摘要
  py -3 scripts/diag/find_orphan_scripts.py --json out.json   # 落清单（归档脚本消费它）
  py -3 scripts/diag/find_orphan_scripts.py --mv          # 直接 git mv 到 _archive/（慎用）

退出码：0 = 判定完成（不代表"没有孤立脚本"）。
"""
import argparse
import json
import os
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8')
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
DIAG = os.path.join(ROOT, 'scripts', 'diag')
CODE_EXT = ('.py', '.ps1', '.bat', '.js')
DOC_ROOTS = ('docs',)
TOKEN = re.compile(r'[A-Za-z_][A-Za-z0-9_]{2,}')


def git(*args):
    r = subprocess.run(['git'] + list(args), cwd=ROOT, capture_output=True, text=True)
    return r.stdout, r.returncode


def collect(root, exts, skip=('__pycache__',)):
    out = []
    for dp, dns, fns in os.walk(root):
        dns[:] = [d for d in dns if d not in skip]
        for fn in fns:
            if os.path.splitext(fn)[1].lower() in exts:
                out.append(os.path.join(dp, fn))
    return out


def tokens_of(path):
    try:
        with open(path, 'r', encoding='utf-8', errors='ignore') as f:
            return set(TOKEN.findall(f.read()))
    except OSError:
        return set()


def rel(p):
    return os.path.relpath(p, ROOT).replace('\\', '/')


def build_index(files):
    """词元 → 提到它的文件列表。单遍 O(files)，不是 O(files*stems)。"""
    idx = {}
    for p in files:
        for t in tokens_of(p):
            idx.setdefault(t, []).append(rel(p))
    return idx


def classify():
    tracked, rc = git('ls-files', 'scripts/diag')
    if rc:
        raise SystemExit('! git ls-files 失败 —— 必须在 git 仓库根目录跑')
    cand = sorted(t for t in tracked.split()
                  if t.startswith('scripts/diag/') and t.endswith('.py')
                  and t.count('/') == 2)
    missing = [c for c in cand if not os.path.isfile(os.path.join(ROOT, c))]
    stems = {os.path.basename(c)[:-3] for c in cand}

    # 未跟踪文件：并发会话可能正在写，本轮不判定、不搬动
    on_disk = {f'scripts/diag/{f}' for f in os.listdir(DIAG)
               if f.endswith('.py') and os.path.isfile(os.path.join(DIAG, f))}
    untracked = sorted(on_disk - set(cand))

    code_files = collect(os.path.join(ROOT, 'scripts'), CODE_EXT)
    doc_files = collect(os.path.join(ROOT, 'docs'), {'.md'})
    doc_files += collect(os.path.join(ROOT, '.agents', 'skills'), {'.md'})
    doc_files += [os.path.join(ROOT, f) for f in
                  ('PROJECT_STATUS.md', 'AGENTS.md', 'README.md')
                  if os.path.isfile(os.path.join(ROOT, f))]

    cidx = build_index(code_files)
    didx = build_index(doc_files)

    wf16 = os.path.join(DIAG, 'wf16_regression.py')
    wf16_src = open(wf16, encoding='utf-8', errors='ignore').read() if os.path.isfile(wf16) else ''
    wf16_listed = {s for s in stems if re.search(r"['\"]%s\.py['\"]" % re.escape(s), wf16_src)}

    rows = []
    for c in cand:
        stem = os.path.basename(c)[:-3]
        rows.append({'rel': c, 'stem': stem,
                     'wf16': stem in wf16_listed,
                     'code_refs': [r for r in cidx.get(stem, []) if r != c],
                     'doc_refs': [r for r in didx.get(stem, []) if r != c]})

    orph = [r for r in rows if not r['wf16'] and not r['code_refs'] and not r['doc_refs']]
    # ⚠️ 判定器**不引用自己**（它只列别人），所以拿同一套判据看它必然是"孤立"——那是误判。
    #    它由 `_archive/README.md` 点名、且是工具本身 ⇒ 属于「保留」侧的锚点，单独豁免。
    orph = [r for r in orph if r['stem'] != 'find_orphan_scripts']
    keep = [r for r in rows if r not in orph]
    return {'cand': len(cand), 'missing': missing, 'untracked': untracked,
            'code_src': len(code_files), 'doc_src': len(doc_files),
            'orphans': orph, 'keep': keep}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--json', default='', help='把孤立清单写成 json')
    ap.add_argument('--mv', action='store_true', help='直接 git mv 进 _archive/')
    ap.add_argument('--quiet', action='store_true')
    a = ap.parse_args()

    r = classify()
    if not a.quiet:
        print(f'候选（git 已跟踪 scripts/diag 顶层 .py）: {r["cand"]}；盘上缺失 {len(r["missing"])}')
        print(f'未跟踪（并发会话可能在写，不判定）      : {len(r["untracked"])}')
        print(f'引用源: 代码 {r["code_src"]} 个 / 文档 {r["doc_src"]} 个')
        print(f'\n孤立（可归档）                          : {len(r["orphans"])}')
        print(f'保留                                    : {len(r["keep"])}')
        print(f'  wf16 点名                             : {len([x for x in r["keep"] if x["wf16"]])}')
        print(f'  被代码引用                            : {len([x for x in r["keep"] if x["code_refs"]])}')
        print(f'  被文档/技能引用                        : {len([x for x in r["keep"] if x["doc_refs"]])}')

    if a.json:
        with open(a.json, 'w', encoding='utf-8') as f:
            json.dump({'cand': r['cand'], 'untracked': r['untracked'],
                       'orphan_count': len(r['orphans']), 'keep_count': len(r['keep']),
                       'orphans': r['orphans'], 'keep': r['keep']},
                      f, ensure_ascii=False, indent=1)
        print(f'清单 → {a.json}')

    if a.mv:
        dst = 'scripts/diag/_archive/'
        os.makedirs(os.path.join(ROOT, dst), exist_ok=True)
        rels = [x['rel'] for x in r['orphans']]
        ok = 0
        for i in range(0, len(rels), 100):          # 分批，命令行长度可控
            batch = rels[i:i + 100]
            out, rc = git('mv', *batch, dst)
            if rc:
                print(f'! 第 {i//100+1} 批 git mv 失败: {out}')
                return 1
            ok += len(batch)
        print(f'[OK] git mv {ok} 个 → {dst}')

    return 0


if __name__ == '__main__':
    sys.exit(main())

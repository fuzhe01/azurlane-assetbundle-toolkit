#!/usr/bin/env python3
"""检查 gallery_src/index.html 的 <script> 块括号平衡（跳过注释与字符串）。"""
import re
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'
src = open(P, encoding='utf-8').read()

# 找出所有 <script>...</script> 块
blocks = []
for m in re.finditer(r'<script[^>]*>(.*?)</script>', src, re.S):
    start = src.count('\n', 0, m.start(1)) + 1
    blocks.append((start, m.group(1)))

print(f'script 块数: {len(blocks)}')

def strip_comments_and_strings(js):
    """去掉 // 与 /* */ 注释、字符串字面量（保留换行以维持行号）。"""
    out = []
    i = 0
    n = len(js)
    while i < n:
        c = js[i]
        # 行注释
        if c == '/' and i + 1 < n and js[i+1] == '/':
            j = js.find('\n', i)
            if j < 0: j = n
            out.append(' ' * (j - i))
            i = j
        # 块注释
        elif c == '/' and i + 1 < n and js[i+1] == '*':
            j = js.find('*/', i + 2)
            if j < 0: j = n
            seg = js[i:j+2]
            out.append(''.join('\n' if ch == '\n' else ' ' for ch in seg))
            i = j + 2
        # 字符串 / 模板串
        elif c in ('"', "'", '`'):
            q = c
            j = i + 1
            while j < n:
                if js[j] == '\\':
                    j += 2
                    continue
                if js[j] == q:
                    j += 1
                    break
                j += 1
            seg = js[i:j]
            out.append(''.join('\n' if ch == '\n' else ' ' for ch in seg))
            i = j
        else:
            out.append(c)
            i += 1
    return ''.join(out)

for start, js in blocks:
    clean = strip_comments_and_strings(js)
    op = clean.count('{'); cl = clean.count('}')
    po = clean.count('('); pc = clean.count(')')
    bo = clean.count('['); bc = clean.count(']')
    ok = (op == cl and po == pc and bo == bc)
    if not ok or len(js) > 5000:
        print(f'\n块起始行 {start}  长度 {len(js)}')
        print(f'  {{ {op} / }} {cl}  {"✅" if op==cl else "❌ 差 " + str(op-cl)}')
        print(f'  ( {po} / ) {pc}  {"✅" if po==pc else "❌ 差 " + str(po-pc)}')
        print(f'  [ {bo} / ] {bc}  {"✅" if bo==bc else "❌ 差 " + str(bo-bc)}')

# 逐行找不平衡点（只在最后那块大 script）
if blocks:
    start, js = blocks[-1]
    clean = strip_comments_and_strings(js)
    depth = 0
    lines = clean.split('\n')
    for i, l in enumerate(lines):
        d = l.count('{') - l.count('}')
        depth += d
        if depth < 0:
            print(f'\n⚠️ 行 {start + i} 出现负深度 {depth}: {l.strip()[:100]}')
            break
    print(f'\n最后一块结束时 depth = {depth}  {"✅" if depth == 0 else "❌"}')
    print(f'（块起始行 {start}）')

# ═══ 🔴 2026-11-06（§296）新增：**node --check 真语法检查** ═══
#
# ## 为什么必须加（本轮的真实事故）
# 上面的括号配平**抓不到顶层的裸注释文字**：
# ```
# 我把一个 /* … */ 注释块从中间截断，留下：
#   try{ … }catch(e){}                 ← 代码，合法
#   为什么不用 dragForAll：…            ← 裸文字，没有 /* 开头
#   … kind=global）。 */               ← 多余 */
# 括号配平全绿（{2366/2366} 等），但整个 <script> 块 SyntaxError ⇒ 页面加载即挂。
# ```
# §290 也踩过同一个坑（注释被吃掉留裸文字），当时也没加这个检查。
# ⇒ **配平 ≠ 语法正确**。必须在 JS 层面真解析一次。
import subprocess as _sub
import shutil as _shutil

_NODE_CANDS = [
    _shutil.which('node'),
    os.path.expanduser(r'~\.dsh\dsh-runtimes\dsh-next-primary-runtime'
                       r'\dependencies\node\bin\node.exe'),
    r'C:\Program Files\nodejs\node.exe',
]
_node = next((c for c in _NODE_CANDS if c and os.path.isfile(c)), None)

if _node and blocks:
    _tmpdir = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '.diag')
    os.makedirs(_tmpdir, exist_ok=True)
    _bad = []
    for _bi, (_start, _js) in enumerate(blocks):
        _p = os.path.join(_tmpdir, f'_chk_blk{_bi}.js')
        with open(_p, 'w', encoding='utf-8') as _f:
            _f.write(_js)
        _r = _sub.run([_node, '--check', _p], capture_output=True, text=True,
                      encoding='utf-8', errors='replace')
        if _r.returncode != 0:
            _tail = ((_r.stderr or '') + (_r.stdout or '')).strip().split('\n')
            _bad.append((_start, '\n'.join(_tail[:6])))
    print()
    if _bad:
        print('❌ node --check 语法错误（配平能过但真解析失败，页面会加载即挂）:')
        for _start, _msg in _bad:
            print(f'  块起始行 {_start}:')
            for _ln in _msg.split('\n'):
                print(f'    {_ln[:160]}')
        sys.exit(1)
    else:
        print(f'✅ node --check 全部 {len(blocks)} 个 script 块语法正确')
else:
    print('⚠️ 未找到 node ⇒ 跳过真语法检查（**这一步不能省，请修 PATH**）')

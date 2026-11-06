#!/usr/bin/env python3
"""§371 补最后 5 处 NO_WINDOW（审核补齐清单）+ chrome_tree 的 2 处合并。

## 为什么要补（审核的实测清单）
```
① run_v2_full.py:101  长跑批处理里的子调用（spine 全量分批，每批 25）
   ⇒ **必须改**（它会被脱离启动）
   ⇒ 且该文件**没有 import paths** ⇒ 用字面量 0x08000000
② chrome_tree.py 4 处（都是控制台程序，被脱离启动时会闪）
   L207 powershell / L331 taskkill / L430 taskkill / L436 taskkill
   （L478 是 docstring 示例，**要跳过**）

⚠️ 另外 chrome_tree 的 L493/L496 已有 creationflags 但**不含 NO_WINDOW**
   ⇒ 调用方传的 flags 若没带 NO_WINDOW，Chrome 启动仍可能弹控制台
   ⇒ 顺手 `| 0x08000000` 合并（低风险，且 Chrome 本身是 GUI 程序，加了也无害）
```

## 文本级插入的三条铁律（§370 我踩两次的教训，审核要求固化）
```
① 插入点前的**非空白最后字符** ∈ {',', '('}  ⇒ 直接插 `name=value, `
② 否则                                        ⇒ 插 `, name=value`
③ 插入点本身是行首空白（`)` 单独成行）        ⇒ **给上一行补逗号**，不能插行首
⇒ 且必须先 `py_compile` **再跑一次真实执行**（编译验不出 NameError）
"""
import io
import os
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
FLAGS = '0x08000000'

# (相对路径, subprocess 调用起始行号)  —— 逐条明确
TARGETS = [
    ('run_v2_full.py', 101),          # 长跑批处理子调用（必须）
    ('diag/chrome_tree.py', 207),     # powershell
    ('diag/chrome_tree.py', 331),     # taskkill
    ('diag/chrome_tree.py', 430),     # taskkill
    ('diag/chrome_tree.py', 436),     # taskkill
]

PAT = re.compile(r'subprocess\.(run|Popen|call|check_output|check_call)\s*\(')


def find_end(lines, start):
    depth = 0
    started = False
    for k in range(start, min(start + 14, len(lines))):
        for ch in lines[k]:
            if ch == '(':
                depth += 1
                started = True
            elif ch == ')':
                depth -= 1
        if started and depth <= 0:
            return k
    return None


def insert_flags(lines, start):
    """按三条铁律插入 creationflags。返回 (是否成功, 说明)。"""
    end = find_end(lines, start)
    if end is None:
        return False, '找不到配对右括号'
    body = '\n'.join(lines[start:end + 1])
    if 'creationflags' in body:
        return False, '已有 creationflags'
    if '**' in body:
        return False, '含 **kwargs 展开（会造成重复键，跳过）'
    ln = lines[end]
    pos = ln.rfind(')')
    if pos < 0:
        return False, '该行没有右括号'
    before = ln[:pos].rstrip()
    if not before:
        prev = lines[end - 1].rstrip() if end > 0 else ''
        # 🔴 铁律③：`)` 单独成行 ⇒ 给上一行补逗号，不能插行首
        if not prev.endswith(','):
            lines[end - 1] = lines[end - 1].rstrip() + ','
        ins = f' creationflags={FLAGS}'
    elif before.endswith(',') or before.endswith('('):
        ins = f' creationflags={FLAGS}, '
    else:
        ins = f', creationflags={FLAGS}'
    lines[end] = ln[:pos] + ins + ln[pos:]
    return True, f'L{end+1} 插入'


def merge_no_window(lines, start):
    """给已有的 `creationflags=flags | CREATE_BREAKAWAY_FROM_JOB` 合并 NO_WINDOW。"""
    end = find_end(lines, start)
    if end is None:
        return False, '找不到右括号'
    body = '\n'.join(lines[start:end + 1])
    if FLAGS in body or 'NO_WINDOW' in body:
        return False, '已含 NO_WINDOW'
    new = body.replace('creationflags=flags | CREATE_BREAKAWAY_FROM_JOB',
                       f'creationflags=flags | CREATE_BREAKAWAY_FROM_JOB | {FLAGS}')
    new = new.replace('creationflags=flags,', f'creationflags=flags | {FLAGS},')
    if new == body:
        return False, '未匹配到已知形态'
    lines[start:end + 1] = new.split('\n')
    return True, '已合并 NO_WINDOW'


def main():
    changed = 0
    for rel, want in TARGETS:
        fp = os.path.join(ROOT, 'scripts', rel.replace('/', os.sep))
        if not os.path.isfile(fp):
            print(f'  ✗ {rel}: 不存在')
            continue
        text = io.open(fp, encoding='utf-8', newline='').read()
        nl = '\r\n' if '\r\n' in text else '\n'
        lines = text.replace('\r\n', '\n').split('\n')
        idx = None
        for d in (0, -1, 1, -2, 2):
            k = want - 1 + d
            if 0 <= k < len(lines) and PAT.search(lines[k]):
                idx = k
                break
        if idx is None:
            print(f'  ✗ {rel}:L{want} 附近无 subprocess 调用')
            continue
        ok, msg = insert_flags(lines, idx)
        if ok:
            io.open(fp, 'w', encoding='utf-8', newline='').write(nl.join(lines))
            print(f'  ✅ {rel}:L{idx+1} {msg}')
            changed += 1
        else:
            print(f'  ⊘ {rel}:L{idx+1} {msg}')

    # chrome_tree 的 493/496 合并 NO_WINDOW
    ct = os.path.join(ROOT, 'scripts', 'diag', 'chrome_tree.py')
    if os.path.isfile(ct):
        text = io.open(ct, encoding='utf-8', newline='').read()
        nl = '\r\n' if '\r\n' in text else '\n'
        lines = text.replace('\r\n', '\n').split('\n')
        for i, l in enumerate(lines):
            if 'proc = subprocess.Popen(cmd, creationflags=' in l and FLAGS not in l:
                ok, msg = merge_no_window(lines, i)
                print(f'  {"✅" if ok else "⊘"} chrome_tree.py:L{i+1} {msg}')
                if ok:
                    changed += 1
        io.open(ct, 'w', encoding='utf-8', newline='').write(nl.join(lines))

    print(f'\n共改 {changed} 处')

    # 编译校验（注意：只验语法，验不出 NameError —— 所以下面还要实跑）
    fails = []
    for f in ('run_v2_full.py', 'diag/chrome_tree.py'):
        fp = os.path.join(ROOT, 'scripts', f.replace('/', os.sep))
        r = subprocess.run([sys.executable, '-m', 'py_compile', fp],
                           capture_output=True, text=True,
                           creationflags=0x08000000)
        if r.returncode != 0:
            fails.append((f, (r.stderr or '')[-200:]))
    if fails:
        for f, e in fails:
            print(f'  ✗ 编译失败 {f}: {e}')
        return 1
    print('✅ 两个文件编译 OK')
    return 0


if __name__ == '__main__':
    sys.exit(main())
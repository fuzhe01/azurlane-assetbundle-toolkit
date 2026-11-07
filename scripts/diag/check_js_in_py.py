#!/usr/bin/env python3
"""S482 用 node --check 检 Python 文件里内嵌的 JS 块语法（替代手写括号计数器）。

## 为什么换掉手写计数器（审核的实证）
```
lint_js_block.py 对 **HEAD 原版也报深度 2（不配平）**
⇒ 根因：正则字面量 `/_/g` 里的 `/` 被判成注释开头或除号
  同类坑：模板串 `\\`a${x} { // }\\`` 里的 `{ }`/`//`、字符串里 `"a/b"` 的 `/`
⇒ 判定「`/` 是除号还是正则开头」需要前一个 token 的上下文
  这是 JS 词法里最难的一块 ⇒ **不要自己写，用 node --check**
```

## 用法（本脚本）
```
python scripts/diag/check_js_in_py.py <py文件> [--show N]
⇒ 自动提取所有 \"\"\" ... \"\"\" 块里的 JS，逐个写临时 .js（UTF-8 / LF / 无 BOM）
⇒ 用 node --check 检查，报出 rc 与 stderr
```
⚠️ 写文件必须用 Python `open(..., encoding='utf-8', newline='\\n')`。
   PowerShell `Set-Content` 会带 BOM/编码问题 ⇒ 坏文件也 rc=0 ⇒ 工具判据被污染
   （审核实测踩过这个坑）。
"""
import io
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8')

NODE = (r'C:\Users\liuyangdang\.dsh\dsh-runtimes\dsh-next-primary-runtime'
        r'\dependencies\node\bin\node.exe')
Q3 = chr(34) * 3


PY_HEADS = ('global ', 'nonlocal ', 'import ', 'from ', 'def ', 'class ',
            'elif ', 'except ', 'else:', 'with ', 'assert ', 'for ',
            'while ', 'if __name__')
PY_TOKENS = ('subprocess.', 'sys.exit', 'sys.path', 'os.path', 'os.environ',
             'io.open', 'json.load', 'print(', 'range(', 'len(', 'enumerate(',
             '.append(', 'None', 'True', 'False')
JS_TOKENS = ('function', '=>', 'const ', 'let ', 'var ', 'window.',
             'document.', 'new ', 'await ', 'async ')


def is_js(js):
    """S483 判是否为 JS（避免把 python 三引号块交给 node --check）。"""
    s = js.strip()
    if not s:
        return False
    for l in s.split(chr(10)):
        st = l.strip()
        if any(st.startswith(h) for h in PY_HEADS):
            return False
    if sum(1 for t in PY_TOKENS if t in s) >= 2:
        return False
    return sum(1 for t in JS_TOKENS if t in s) >= 2

def check_file(py_path, show=0):
    src = io.open(py_path, encoding='utf-8', errors='ignore').read()
    lines = src.split('\n')
    # 三引号成对：奇数索引为开、偶数索引为闭
    idx = [k for k, l in enumerate(lines) if Q3 in l]
    if len(idx) < 2:
        print('%s: 无三引号块' % os.path.basename(py_path))
        return 0
    pairs = []
    for i in range(0, len(idx) - 1, 2):
        pairs.append((idx[i], idx[i + 1]))
    print('=' * 70)
    print('%s : %d 个三引号块' % (os.path.basename(py_path), len(pairs)))
    print('=' * 70)
    bad = 0
    for n, (a, b) in enumerate(pairs):
        js = '\n'.join(lines[a + 1:b])
        if not js.strip():
            continue
        # S483 三层判据：先排除 python 专属，再要求 JS 强特征 ≥2（替换旧的单层粗筛）
        if not is_js(js):
            print('  块%d (L%d~L%d): 跳过（判为 Python/非JS）' % (n, a + 2, b))
            continue
        tmp = os.path.join(r'D:\azurlane-assetbundle-toolkit', '.diag',
                           'jsblock_%d_%d.js' % (os.getpid(), n))
        io.open(tmp, 'w', encoding='utf-8', newline='\n').write(js)
        r = subprocess.run([NODE, '--check', tmp], capture_output=True, text=True,
                           encoding='utf-8', errors='replace', timeout=90,
                           creationflags=0x08000000)
        ok = r.returncode == 0
        print('  块%d (L%d~L%d, %d 字): %s'
              % (n, a + 2, b, len(js), 'OK' if ok else '**FAIL**'))
        if not ok:
            bad += 1
            err = (r.stderr or '').strip()
            for el in err.split('\n')[:8]:
                print('      %s' % el[:110])
            if show:
                for el in js.split('\n')[-show:]:
                    print('      | %s' % el[:104])
        try:
            os.remove(tmp)
        except OSError:
            pass
    print('')
    print('%s ⇒ %s' % (os.path.basename(py_path),
                       '✅ 全部合法' if bad == 0 else '❌ %d 块有语法错' % bad))
    return bad


def main():
    if len(sys.argv) < 2:
        print('用法: check_js_in_py.py <py文件|--all>')
        return 2
    show = 0
    if '--show' in sys.argv:
        show = int(sys.argv[sys.argv.index('--show') + 1])
    targets = []
    if sys.argv[1] == '--all':
        d = r'D:\azurlane-assetbundle-toolkit\scripts\diag'
        for f in sorted(os.listdir(d)):
            if f.endswith('.py'):
                targets.append(os.path.join(d, f))
    else:
        targets = [sys.argv[1]]
    total = 0
    for t in targets:
        if not os.path.isfile(t):
            continue
        try:
            total += check_file(t, show)
        except subprocess.TimeoutExpired:
            print('%s: node --check 超时' % t)
    print('')
    print('=== 总语法错块数: %d ===' % total)
    return 0 if total == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
#!/usr/bin/env python3
"""S516 给剩余 49 个无闸门脚本补上（含 interact_verify / diag_clip_finished 等）。

## 为什么这批漏了
```
前两轮只补了「有 def main()」和「有 if __name__」的
⇒ 这批用的是别的结构（例如 `def run()` + 顶层调用、或 `if __name__...` 带参数、
   或者 main 定义在别名函数里）
⇒ 必须按「**任何会执行 chrome_tree.launch 的脚本**」一律补，不看结构
```

## 插入位置策略（三种，按优先级）
```
① 有 `if __name__ == '__main__':` ⇒ 插在它**之前**（顶层执行前）
② 有 `def main(` ⇒ 插在函数体第一行
③ 都没有 ⇒ 插在**第一次出现 `import chrome_tree` 或 `chrome_tree.launch` 之前**
   （用模块级 guard：import 时就挡住，最粗暴但最可靠）
```
"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
DIAG = os.path.join(ROOT, 'scripts', 'diag')
SKIP = {'probe_guard.py', 'harden_probe_guard.py', 'apply_probe_guard.py',
        'chrome_tree.py'}     # chrome_tree 是库本身，不加


def mk_guard(name, indent=''):
    i = indent
    return [
        i + '# S516 资源闸门：Chrome 并发会打满 CPU（实测 32 进程 + 2 探针 = 100%）',
        i + 'try:',
        i + '    import probe_guard',
        i + '    if not probe_guard.ensure_single(%r):' % name,
        i + "        print('[SKIP] Chrome 进程过多 ⇒ 本脚本退出')",
        i + '        raise SystemExit(2)',
        i + 'except SystemExit:',
        i + '    raise',
        i + 'except Exception:',
        i + '    pass',
    ]


def main():
    fixed, miss = [], []
    for f in sorted(os.listdir(DIAG)):
        if not f.endswith('.py') or f in SKIP:
            continue
        p = os.path.join(DIAG, f)
        src = io.open(p, encoding='utf-8', errors='ignore').read()
        if 'chrome_tree.launch' not in src:
            continue
        if 'probe_guard' in src:
            continue
        name = f[:-3]
        lines = src.split('\n')
        done = False

        # ① if __name__ == '__main__'
        for idx, l in enumerate(lines):
            if re.match(r"^if __name__ == ['\"]__main__['\"]", l):
                lines[idx:idx] = mk_guard(name)
                done = True
                break
        # ② def main(
        if not done:
            for idx, l in enumerate(lines):
                if re.match(r'^def main\(', l):
                    lines[idx + 1:idx + 1] = mk_guard(name, '    ')
                    done = True
                    break
        # ③ 插在第一次 chrome_tree.launch 之前（模块级）
        if not done:
            for idx, l in enumerate(lines):
                if 'chrome_tree.launch' in l:
                    # 往上退到该语句所属的 def/顶层块起点之前
                    j = idx
                    while j > 0 and not re.match(r'^(def |class |if __name__)', lines[j]):
                        j -= 1
                    lines[j:j] = mk_guard(name)
                    done = True
                    break

        if not done:
            miss.append(f)
            continue
        io.open(p, 'w', encoding='utf-8', newline='').write('\n'.join(lines))
        fixed.append(f)

    print('已补 %d 个' % len(fixed))
    for f in fixed[:20]:
        print('  + %s' % f)
    if len(fixed) > 20:
        print('  ... 还有 %d 个' % (len(fixed) - 20))
    if miss:
        print('')
        print('⚠️ 无法插入 %d 个: %s' % (len(miss), miss[:10]))

    # 复核
    print('')
    left = []
    for f in sorted(os.listdir(DIAG)):
        if not f.endswith('.py') or f in SKIP:
            continue
        p = os.path.join(DIAG, f)
        s = io.open(p, encoding='utf-8', errors='ignore').read()
        if 'chrome_tree.launch' in s and 'probe_guard' not in s:
            left.append(f)
    print('复核：仍无闸门 %d 个 %s' % (len(left), left[:8] if left else '✅ 全有'))
    return 0


if __name__ == '__main__':
    sys.exit(main())
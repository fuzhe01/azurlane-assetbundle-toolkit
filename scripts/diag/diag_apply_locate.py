"""诊断 view.set 未接线：静态定位三个 apply，确认渲染那个。

## 背景（三次尝试都失败）
```
第1版：refit 里 z = z * _uv.zoom    → 累乘
第2版：作用域错（try 内定义、try 外用）+ 脚本截断某行
第3版：三轴在 try 前算、只读不写回 → 语法 PASS，但 scale.x 仍恒 1

自检结果：view②③④ 全 FAIL（scale.x 1→1，x 0→0，y 0→0）
__l2ApplyModel 读到 undefined ⇒ 我插入的代码没被执行
```

## 本脚本要回答
```
① index.html 里到底有几个 apply？各自在哪个函数/闭包里？
② 含 mdl.scale.set 的那个 apply，它的完整函数体是什么？
③ 它被谁调用？（能否到调用点）
④ mdl 在那个作用域里是什么？
```
"""
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'
lines = io.open(P, encoding='utf-8').read().split('\n')

print('=== ① 所有 apply 的定义 ===')
defs = []
for i, l in enumerate(lines, 1):
    s = l.strip()
    # 各种定义形态
    if re.match(r'^(const|let|var)\s+apply\s*=', s) or \
       re.match(r'^function\s+apply\s*\(', s):
        defs.append((i, s[:80]))
for n, t in defs:
    print('  L%-6d %s' % (n, t))

print()
print('=== ② 每个 apply 的函数体范围与是否含 mdl.scale.set ===')
for n, t in defs:
    # 从定义行向后找到配对的 }
    depth = 0
    started = False
    end = n - 1
    for j in range(n - 1, min(n + 400, len(lines))):
        cur = lines[j]
        # 粗略计数（忽略字符串里的括号，够用）
        depth += cur.count('{') - cur.count('}')
        if '{' in cur:
            started = True
        if started and depth <= 0 and j > n - 1:
            end = j
            break
    body = '\n'.join(lines[n - 1:end + 1])
    has_scale = 'mdl.scale' in body
    has_userView = '__l2UserView' in body
    has_applyModel = '__l2ApplyModel' in body
    has_mdl = re.search(r'\bmdl\b', body) is not None
    print('  L%-6d…L%-6d  len=%-5d  mdl=%-5s scale=%-5s userView=%-5s applyModel=%s'
          % (n, end + 1, end - n + 2, has_mdl, has_scale, has_userView, has_applyModel))

print()
print('=== ③ 含 mdl.scale 的那个 apply 完整函数体（前 90 行）===')
for n, t in defs:
    depth = 0
    started = False
    end = n - 1
    for j in range(n - 1, min(n + 400, len(lines))):
        cur = lines[j]
        depth += cur.count('{') - cur.count('}')
        if '{' in cur:
            started = True
        if started and depth <= 0 and j > n - 1:
            end = j
            break
    body = '\n'.join(lines[n - 1:end + 1])
    if 'mdl.scale' in body:
        print('  >>> apply 定义在 L%d，结束 L%d' % (n, end + 1))
        for k in range(n - 1, min(n + 89, end + 1)):
            print('  %5d| %s' % (k + 1, lines[k][:100]))
        break

print()
print('=== ④ refit 的定义位置与它调用的 apply ===')
for i, l in enumerate(lines, 1):
    if re.search(r'function\s+refit\s*\(', l):
        print('  refit 定义 L%d' % i)
        # 找函数体里的 apply() 调用
        for j in range(i - 1, min(i + 120, len(lines))):
            if 'apply()' in lines[j]:
                print('     L%-5d %s' % (j + 1, lines[j].strip()[:70]))
        break

print()
print('=== ⑤ __l2ApplyModel 是否还在文件里 ===')
for i, l in enumerate(lines, 1):
    if '__l2ApplyModel' in l:
        print('  L%-5d %s' % (i, l.strip()[:90]))

print()
print('=== ⑥ __l2RefitNow 的调用点（看谁触发 refit）===')
for i, l in enumerate(lines, 1):
    if '__l2RefitNow' in l and 'window.__l2RefitNow' not in l:
        print('  L%-5d %s' % (i, l.strip()[:80]))
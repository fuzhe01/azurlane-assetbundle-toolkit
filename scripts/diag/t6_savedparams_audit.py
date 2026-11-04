#!/usr/bin/env python3
"""T6 竞态取证（离线静态分析）：`_savedParameters` 的所有写入者与语义。

## T6 原文
> 我这一轮在**三处**写了 `_savedParameters`（三层跟随、`costumePins` 重申、丝袜 follow），
> 而**另一会话**在 `saveParameters()` 上打了拦截钩子。两者语义冲突：
> · 我的写法：写完立刻改存档，让 `loadParameters` 复原成我的值
> · 他们的写法：包 `saveParameters`，对「目标变体没有任何曲线」的参数**跳过保存**
> ⇒ 可能互相覆盖，表现为「有时生效有时不生效」。

## 取证方法（离线，不启浏览器）
对 `gallery_src/index.html` 做 AST 级别的文本分析：
1. 找出所有 `_savedParameters[ix] = v` 写入点
2. 找出 `saveParameters` 包装钩子
3. 判定它们的**触发时机**（每帧？仅 pin？仅初始化？）

## 判据（什么算「真竞态」）
同一个参数在同一帧内被**两个不同写入者**写、且值不同 ⇒ 竞态。
若写入者之间是「先写的必被后写的覆盖、且后写的语义更权威」⇒ 只是顺序，不是竞态。
"""
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'
src = open(P, encoding='utf-8').read()
lines = src.split('\n')


def ctx(n, before=8, after=4):
    a = max(0, n - before)
    b = min(len(lines), n + after)
    return '\n'.join('%5d| %s' % (i + 1, lines[i][:112]) for i in range(a, b))


print('=' * 96)
print('T6 取证：`_savedParameters` 写入者全景')
print('=' * 96)

# ① 所有写入点
writes = []
for i, l in enumerate(lines):
    if re.search(r'_savedParameters\s*\[\s*\w+\s*\]\s*=', l) or \
       re.search(r'_savedParameters\s*=\s*new', l):
        writes.append(i + 1)

print(f'\n【① 直接写入点 {len(writes)} 处】')
for n in writes:
    print(f'\n--- L{n} ---')
    print(ctx(n, 6, 3))

# ② saveParameters 钩子
print('\n' + '=' * 96)
print('【② saveParameters 包装钩子】')
print('=' * 96)
hooks = []
for i, l in enumerate(lines):
    if 'saveParameters' in l:
        hooks.append(i + 1)
print(f'  出现 {len(hooks)} 处: {hooks}')
for n in hooks:
    print(f'\n--- L{n} ---')
    print(ctx(n, 5, 4))

# ③ 判定：每帧 vs 一次性
print('\n' + '=' * 96)
print('【③ 触发时机判定】')
print('=' * 96)
print('''  需人工读上面上下文判断。关键问题：
  · 写入点是否在 `beforeModelUpdate`（每帧）里？
  · 是否在 `costumePins()`（每帧重申）里？
  · 钩子是否替换了 `core.saveParameters`（每帧被 cubism 内部调用）？
''')

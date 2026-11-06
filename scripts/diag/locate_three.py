#!/usr/bin/env python3
"""定位审核指出的三处（一次性只读盘点，输出短）。"""
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'
L = io.open(P, encoding='utf-8', newline='').read().split('\n')

print('=== A) ||mdl 兜底 ===')
for i, l in enumerate(L):
    if '||mdl' in l:
        print(f'  L{i+1}: {l.strip()[:110]}')

print('\n=== B) _pinT / _frz 的 on 与 off ===')
for i, l in enumerate(L):
    s = l.strip()
    if "_pinT" in s and "on(" in s:
        print(f'  on _pinT  L{i+1}: {s[:100]}')
    if "_frz" in s and "on(" in s:
        print(f'  on _frz   L{i+1}: {s[:100]}')
for i, l in enumerate(L):
    s = l.strip()
    if 'my.off=' in s:
        print(f'  my.off    L{i+1}: {s[:120]}')

print('\n=== C) armIdleAutoTimer 调用点 ===')
for i, l in enumerate(L):
    if 'armIdleAutoTimer' in l:
        print(f'  L{i+1}: {l.strip()[:110]}')

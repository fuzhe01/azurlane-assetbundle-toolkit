#!/usr/bin/env python3
"""核对两端口服务的内容是否含本轮改动（避免 PowerShell 引号地狱）。"""
import hashlib
import sys
import urllib.request

sys.stdout.reconfigure(encoding='utf-8')

KEYS = [
    b"Object.defineProperty(window,'COSTUME_LINK'",
    b"loadRaycastOrder",
    b"__l2TwDbg",
    b"_flagOn",
    b"t._com = { active",
]
NAMES = ["COSTUME_LINK导出", "loadRaycastOrder", "__l2TwDbg", "_flagOn", "t._com"]

for port in (8777, 8778):
    try:
        b = urllib.request.urlopen(f'http://127.0.0.1:{port}/gallery_v2/index.html',
                                   timeout=8).read()
        print(f'{port}: {len(b)} 字节  md5={hashlib.md5(b).hexdigest()[:16]}')
        for k, n in zip(KEYS, NAMES):
            print(f'    {n:<18} {k in b}')
    except Exception as e:
        print(port, 'FAIL', type(e).__name__)

print()
loc = open(r'Output\gallery_v2\index.html', 'rb').read()
src = open(r'gallery_src\index.html', 'rb').read()
print(f'运行目录 {len(loc)}  md5={hashlib.md5(loc).hexdigest()[:16]}')
print(f'源码正本 {len(src)}  md5={hashlib.md5(src).hexdigest()[:16]}')
print(f'两文件相同: {loc == src}')
for k, n in zip(KEYS, NAMES):
    print(f'  {n:<18} 运行={k in loc}  源码={k in src}')

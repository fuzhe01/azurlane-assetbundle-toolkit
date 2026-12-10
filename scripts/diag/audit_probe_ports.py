"""只读扫：scripts/diag 里所有写死默认端口的探针，找还有哪些连错端口。"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
D = r'D:\azurlane-assetbundle-toolkit\scripts\diag'

print('=== 探针默认端口（非 8777 的标红）===')
bad = []
for fn in sorted(os.listdir(D)):
    if not fn.endswith('.py'):
        continue
    p = os.path.join(D, fn)
    try:
        s = io.open(p, encoding='utf-8', errors='replace').read()
    except OSError:
        continue
    hits = []
    for m in re.finditer(r"GALLERY_PORT['\"]?\s*,\s*['\"]?(\d{4})", s):
        hits.append(int(m.group(1)))
    for m in re.finditer(r"localhost[:/]?['\"]?\s*,\s*(\d{4})", s):
        hits.append(int(m.group(1)))
    # 直接写 127.0.0.1:xxxx/index.html 的
    for m in re.finditer(r'127\.0\.0\.1:(\d{4})/gallery_v2', s):
        hits.append(int(m.group(1)))
    bad_ports = [v for v in hits if v != 8777]
    if bad_ports:
        print('  🔴 %-42s 端口=%s' % (fn, sorted(set(bad_ports))))
        bad.append(fn)

print()
print('非 8777 的探针数:', len(bad))
print('（未必都是错——有些是 CDP 调试端口，需逐个确认）')
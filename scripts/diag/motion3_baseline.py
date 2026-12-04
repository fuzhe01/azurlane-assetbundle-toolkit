#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""备份全库 motion3 清单（路径 + 大小 + sha256），供全量重跑后零回退比对。

Output/ 不在 git 里，重写 8270 个文件前必须有可回退证据。
"""
import hashlib
import io
import json
import os
import sys

OUT = r'D:\azurlane-assetbundle-toolkit\Output\Live2D'
DEST = r'D:\azurlane-assetbundle-toolkit\.diag\motion3_baseline.json'


def sha256(p, chunk=1 << 20):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        while True:
            b = f.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def main():
    rows = []
    n = 0
    total_bytes = 0
    for model in sorted(os.listdir(OUT)):
        mp = os.path.join(OUT, model, 'motion')
        if not os.path.isdir(mp):
            continue
        for fn in sorted(os.listdir(mp)):
            if not fn.endswith('.motion3.json'):
                continue
            fp = os.path.join(mp, fn)
            try:
                st = os.stat(fp)
                h = sha256(fp)
            except Exception as e:
                print('跳过 %s: %s' % (fp, e))
                continue
            rows.append({'p': os.path.relpath(fp, OUT).replace('\\', '/'),
                         'b': st.st_size, 'h': h})
            n += 1
            total_bytes += st.st_size
            if n % 1000 == 0:
                print('  ... %d 个' % n)

    os.makedirs(os.path.dirname(DEST), exist_ok=True)
    io.open(DEST, 'w', encoding='utf-8', newline='\n').write(
        json.dumps({'count': n, 'bytes': total_bytes, 'files': rows},
                   ensure_ascii=False, indent=0))
    print()
    print('清单已写: %s' % DEST)
    print('文件数: %d   总大小: %.1f MB' % (n, total_bytes / 1024 / 1024))


if __name__ == '__main__':
    sys.exit(main())

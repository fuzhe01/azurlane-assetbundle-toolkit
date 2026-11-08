#!/usr/bin/env python3
"""S729 看 aersasi_3 的 headClick 详细（drift 基线与判定值）。"""
import json
import os
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'


def main():
    out = subprocess.run([sys.executable, 'scripts/diag/interact_verify.py'],
                         cwd=ROOT, capture_output=True, text=True,
                         encoding='utf-8', errors='replace',
                         creationflags=0x08000000).stdout
    m = re.search(r'=====\s*aersasi_3(.*?)(?=====|\Z)', out, re.S)
    if not m:
        print('未找到 aersasi_3 段')
        return 1
    body = m.group(1)
    i = body.find('"headClick"')
    if i < 0:
        print('未找到 headClick')
        return 1
    j = body.find('{', i)
    depth = 0
    seg = None
    for k in range(j, len(body)):
        if body[k] == '{':
            depth += 1
        elif body[k] == '}':
            depth -= 1
            if depth == 0:
                seg = body[j:k + 1]
                break
    try:
        d = json.loads(seg)
    except Exception as e:
        print('解析失败 %s' % e)
        print(str(seg)[:600])
        return 1
    print('=' * 92)
    print('S729 aersasi_3 headClick 详细')
    print('=' * 92)
    for k in ('mode', 'ok', 'costume', 'costumeValBefore', 'costumeValAfter',
              'moved', 'stable', 'stableWaits', 'waited', 'drift', 'assert',
              'missing', 'geom'):
        print('  %-18s %s' % (k, json.dumps(d.get(k), ensure_ascii=False)[:120]))
    vt = d.get('valTrace')
    print('  %-18s %s' % ('valTrace', json.dumps(vt, ensure_ascii=False)[:240]))
    print('  %-18s %s' % ('pill', str(d.get('pill'))[:60]))
    return 0


if __name__ == '__main__':
    sys.exit(main())
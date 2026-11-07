#!/usr/bin/env python3
"""S614 读 aersasi_3 的 headClick.drift 与 valTrace，定位 S613 为何仍未命中。"""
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
    print('=' * 88)
    print('S614 aersasi_3 headClick 的 drift / valTrace / 断言')
    print('=' * 88)
    # 找 aersasi_3 段
    m = re.search(r'=====\s*aersasi_3(.*?)(?=====|\Z)', out, re.S)
    if not m:
        print('未找到 aersasi_3 段')
        return 1
    body = m.group(1)
    # 提取 headClick 的 json
    i = body.find('"headClick"')
    if i < 0:
        print('未找到 headClick')
        return 1
    # 从 { 到匹配 }
    j = body.find('{', i)
    depth = 0
    for k in range(j, len(body)):
        if body[k] == '{':
            depth += 1
        elif body[k] == '}':
            depth -= 1
            if depth == 0:
                seg = body[j:k + 1]
                break
    else:
        seg = body[j:j + 2000]
    try:
        d = json.loads(seg)
    except Exception as e:
        print('解析失败: %s' % e)
        print(seg[:600])
        return 1

    for k in ('mode', 'ok', 'costume', 'costumeValBefore', 'costumeValAfter',
              'moved', 'stable', 'stableWaits', 'waited', 'drift', 'assert'):
        print('  %-18s %s' % (k, json.dumps(d.get(k), ensure_ascii=False)[:150]))
    vt = d.get('valTrace')
    print('  %-18s %s' % ('valTrace', json.dumps(vt, ensure_ascii=False)[:220]))
    return 0


if __name__ == '__main__':
    sys.exit(main())
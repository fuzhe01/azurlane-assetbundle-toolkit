#!/usr/bin/env python3
"""S491 打印 aersasi_3 的 assert 明细（定位是哪一条红了）。"""
import io
import json
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else '.diag\\intv_J.txt'
    t = io.open(ROOT + '\\' + path, encoding='utf-8', errors='ignore').read()
    blocks = re.split(r'=====\s*', t)
    for b in blocks:
        if 'aersasi_3' not in b or 'headClick' not in b:
            continue
        # 从块里抠出 headClick 的 JSON 片段
        i = b.find('"headClick"')
        if i < 0:
            continue
        seg = b[i:]
        # 尝试配平取出 JSON
        depth = 0
        end = 0
        started = False
        for k, ch in enumerate(seg):
            if ch == '{':
                depth += 1
                started = True
            elif ch == '}':
                depth -= 1
                if started and depth == 0:
                    end = k + 1
                    break
        frag = '{' + seg[seg.find('{') + 1:end] if False else seg[seg.find('{'):end]
        try:
            d = json.loads(frag)
        except Exception as e:
            print('解析失败: %s' % e)
            print(frag[:800])
            return 1
        print('=' * 70)
        print('aersasi_3 headClick 明细')
        print('=' * 70)
        for k, v in d.items():
            print('  %-20s = %s' % (k, json.dumps(v, ensure_ascii=False)[:150]))
        print('')
        print('--- assert 逐条 ---')
        for k, v in (d.get('assert') or {}).items():
            print('  %-24s %s' % (k, '✅' if v else '❌'))
        return 0
    print('未找到 aersasi_3 的 headClick')
    return 1


if __name__ == '__main__':
    sys.exit(main())
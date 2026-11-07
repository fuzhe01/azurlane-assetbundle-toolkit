#!/usr/bin/env python3
"""S606 定位：interact_verify 的 5 个模型里哪些 headClick 失败。

## 现象
```
连跑 5 次：5/5 都报 `✗ 未通过: ['headClick']`
但最后一次输出里 headClick 的 ok=true（那是**最后一个模型**的）
⇒ 说明**多个模型循环**中，前面的模型 headClick 失败
```
"""
import io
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
    print('S606 每个模型的 headClick 结果')
    print('=' * 88)
    # 找每个 "===== <model>" 段
    segs = re.split(r'=====\s*(\S+)\s*', out)
    for i in range(1, len(segs) - 1, 2):
        model = segs[i]
        body = segs[i + 1]
        if not body.strip().startswith('{'):
            continue
        try:
            d = json.loads(body.strip().split('\n总判定')[0]
                           .split('\n  ✗')[0].split('\n  ✓')[0].strip())
        except Exception:
            # 退路：找 headClick 块
            m = re.search(r'"headClick":\s*\{(.*?)\n \}', body, re.S)
            if m:
                try:
                    hc = json.loads('{' + m.group(1).replace('\n', '') + '}')
                except Exception:
                    hc = {}
                print('  %-16s headClick ok=%r played=%r grpAfter=%r'
                      % (model, hc.get('ok'), hc.get('played'), hc.get('grpAfter')))
            else:
                print('  %-16s 无法解析' % model)
            continue
        hc = d.get('headClick') or {}
        print('  %-16s headClick ok=%r played=%r want=%r costume=%r mode=%r'
              % (model, hc.get('ok'), hc.get('played'), hc.get('wantName'),
                 hc.get('costume'), hc.get('mode')))
        a = hc.get('assert') or {}
        if not hc.get('ok'):
            print('        assert=%s' % json.dumps(a, ensure_ascii=False)[:120])
    return 0


if __name__ == '__main__':
    sys.exit(main())